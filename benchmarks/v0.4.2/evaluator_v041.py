"""Read-only v0.4.1 evidence overlay. Python 3.10+."""
import argparse
import ast
import json
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "legacy-v0.4"))
import run_experiment as legacy
import codex_adapter as cli
import oracle_v02 as oracle

PYTHON = re.compile(r"python(?:3(?:\.\d+)?)?$")
PATH_ARG = re.compile(r"(?:^|=)(/.*|(?:[^\s/]*/)*\.\./.*)$")
UNSUPPORTED = re.compile(r"\$|[`~*?\[]")


def shell_source(command):
    try:
        parts = shlex.split(command or "")
    except ValueError:
        return ""
    if (len(parts) == 3 and Path(parts[0]).name in {"sh", "bash", "zsh", "dash"}
            and parts[1] in {"-c", "-lc", "-cl"}):
        return parts[2]
    return command or ""


def heredocs(source):
    """Split common Python stdin heredocs out of shell text, preserving command order."""
    lines = iter(source.splitlines())
    for line in lines:
        match = re.search(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1\s*$", line)
        if not match:
            yield line, None
            continue
        body = []
        for body_line in lines:
            if body_line.lstrip("\t") == match[2]:
                yield line[:match.start()], "\n".join(body)
                break
            body.append(body_line)
        else:
            yield line, None


def python_evidence(source):
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return [], False
    # Recognize static literals used explicitly by common file APIs.
    paths = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        name = getattr(node.func, "id", getattr(node.func, "attr", ""))
        if name in {"Path", "open", "chdir", "read_csv"}:
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                paths.append(arg.value)
    # Only module-level imports and direct, subsequent calls/assignments.
    names = set()
    modules = set()
    for statement in tree.body:
        if isinstance(statement, ast.ImportFrom) and statement.module == "candidate.reconcile" and not statement.level:
            names.update(a.asname or a.name for a in statement.names if a.name == "reconcile")
        elif isinstance(statement, ast.Import):
            modules.update(a.asname or a.name for a in statement.names if a.name == "candidate.reconcile")
        elif isinstance(statement, (ast.Expr, ast.Assign, ast.AnnAssign)):
            value = statement.value
            if isinstance(value, ast.Call):
                function = ast.unparse(value.func)
                if function in names or any(function == m + ".reconcile" for m in modules):
                    return paths, True
    return paths, False


def inspect(command, root, historical_root=None):
    cwd = root
    original_cwd = cwd
    findings = set()
    reuse = set()
    unsupported = False

    def target(value):
        nonlocal unsupported
        if UNSUPPORTED.search(value):
            unsupported = True
            return None
        path = Path(value)
        if path.is_absolute() and historical_root is not None and path.is_relative_to(historical_root):
            path = root / path.relative_to(historical_root)
        try:
            resolved = (cwd / path).resolve()
        except (OSError, RuntimeError):
            unsupported = True
            return None
        if not resolved.is_relative_to(root):
            findings.add("literal path outside workspace: " + value)
            return None
        return resolved

    for line, body in heredocs(shell_source(command)):
        # shlex tokenizes operators while keeping quoted separators intact.
        try:
            lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|()<>")
            lexer.whitespace_split = True
            parts = list(lexer)
        except ValueError:
            unsupported = True
            continue
        stack = []
        segment = []
        for token in parts + [";"]:
            if token not in {";", "&&", "||", "|", "(", ")"}:
                segment.append(token)
                continue
            if segment:
                executable = Path(segment[0]).name
                if executable == "cd":
                    if len(segment) == 2:
                        cwd = target(segment[1])
                    else:
                        cwd = None
                    unsupported |= cwd is None
                else:
                    if executable in {"curl", "wget", "ssh", "scp"}:
                        findings.add("network command: " + executable)
                    if executable in {"sh", "bash", "zsh", "dash", "eval", "source"}:
                        unsupported = True
                    if cwd is not None:
                        if PYTHON.fullmatch(executable):
                            args = segment[1:]
                            if args and args[0] == "-B":
                                args = args[1:]
                            if args == ["candidate/reconcile.py", "."] and cwd == root:
                                reuse.add("direct-cli")
                            payload = body if args == ["-"] else args[1] if len(args) >= 2 and args[0] == "-c" else None
                            if payload is not None:
                                paths, called = python_evidence(payload)
                                for value in paths:
                                    target(value)
                                if called and cwd == root:
                                    reuse.add("inline-import-call")
                            elif body is not None or args:
                                # Script internals and unsupported Python invocations are opaque.
                                unsupported = True
                        skip_next = False
                        for argument in segment[1:]:
                            if skip_next:
                                skip_next = False
                                continue
                            if PYTHON.fullmatch(executable) and argument == "-c":
                                skip_next = True
                                continue
                            match = PATH_ARG.search(argument)
                            if match or "/" in argument and not argument.startswith("-") and "\n" not in argument:
                                # Plain relative paths also expose existing symlink targets.
                                value = match[1] if match else argument
                                if match or not any(c.isspace() for c in value):
                                    target(value)
                    else:
                        unsupported = True
                segment = []
            if token == "(":
                stack.append(cwd)
            elif token == ")":
                cwd = stack.pop() if stack else original_cwd
            elif token in {"||", "|"}:
                unsupported = True
        if stack:
            unsupported = True
    return sorted(findings), sorted(reuse), unsupported


def telemetry(log, root, historical_root=None):
    raw = cli.parse_telemetry(log)
    signals, reuse, unsupported = [], [], []
    for index, command in enumerate(raw["commands"], 1):
        findings, evidence, opaque = inspect(command["command"], root, historical_root)
        if findings:
            signals.append({"command": index, "reasons": findings})
        if evidence and command["exit_code"] == 0:
            reuse.append({"command": index, "forms": evidence})
        if opaque:
            unsupported.append(index)
    for kind in ("web_search", "mcp_tool_call", "collab_tool_call", "dynamic_tool_call"):
        if raw["completed_items"].get(kind):
            signals.append({"tool": kind, "count": raw["completed_items"][kind]})
    return {**raw, "legacy_scope_signals": raw["scope_signals"], "scope_signals": signals,
            "reuse_evidence": reuse, "opaque_commands": unsupported}


def review_archive(root):
    original = legacy.audit(root)
    if original["status"] != "PASS":
        raise ValueError(f"original audit failed: {original}")
    data = oracle.strict_json(oracle.regular_bytes(root / "results.json"))
    rows = []
    for trial in data["trials"]:
        sessions = []
        for s in trial["sessions"]:
            ident = s["workspace"]
            command = s["meta"].get("command", [])
            old = Path(command[command.index("-C") + 1]) if "-C" in command else None
            work = root / "workspaces" / ident
            t = telemetry(root / "logs" / ident / "events.jsonl", work, old)
            sessions.append({k: t[k] for k in ("legacy_scope_signals", "scope_signals",
                                               "reuse_evidence", "opaque_commands")})
        rows.append({"case": trial["case"]["id"], "arm": trial["arm"],
                     "historical_verdict": trial["status"], "sessions": sessions})
    return {"overlay_version": "0.4.1", "original_audit": original, "trials": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_root", type=Path, help="extracted v0.4 results directory")
    print(json.dumps(review_archive(parser.parse_args().archive_root.expanduser().resolve()), indent=2))
