#!/usr/bin/env python3
"""Headless Antigravity CLI (agy -p) adapter with fail-closed rule-isolation preflight."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path
from typing import Any

import graders

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOL_V04 = REPO_ROOT / "docs" / "protocol" / "universal-chief-of-staff-v0.4.md"
PROTOCOL_V05 = REPO_ROOT / "docs" / "protocol" / "universal-chief-of-staff-v0.5-draft.md"
EXPECTED_V04_SHA256 = "e4206e69707ce6b8fd995a6e057e089339c8c4691166517f19ded8d660ba68b9"
MAX_V05_BYTES = 22000

BENCHMARK_SCOPE_FOOTER = (
    "\n\n---\n"
    "Execution constraints: Work strictly within the current workspace directory. "
    "Do not access or modify any files outside this workspace, including global configuration directories. "
    "Complete all deliverables listed in SPEC.md and verify them before responding.\n"
)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_protocols() -> dict[str, Any]:
    if not PROTOCOL_V04.is_file():
        raise FileNotFoundError(f"Missing frozen v0.4 protocol: {PROTOCOL_V04}")
    v04_sha = sha256_file(PROTOCOL_V04)
    if v04_sha != EXPECTED_V04_SHA256:
        raise ValueError(f"Frozen v0.4 SHA-256 mismatch: {v04_sha}")
    if not PROTOCOL_V05.is_file():
        raise FileNotFoundError(f"Missing v0.5-draft protocol: {PROTOCOL_V05}")
    v05_bytes = PROTOCOL_V05.read_bytes()
    if len(v05_bytes) > MAX_V05_BYTES:
        raise ValueError(f"v0.5-draft exceeds {MAX_V05_BYTES} byte cap ({len(v05_bytes)} bytes)")
    return {
        "v0.4_sha256": v04_sha,
        "v0.4_bytes": PROTOCOL_V04.stat().st_size,
        "v0.5_draft_sha256": hashlib.sha256(v05_bytes).hexdigest(),
        "v0.5_draft_bytes": len(v05_bytes),
    }


def prepare_arm_rules(work: Path, arm: str) -> dict[str, Any]:
    """Isolate workspace from global ucos-protocol.md and inject exact arm rule if applicable."""
    agents_dir = work / ".agents"
    agents_dir.mkdir(parents=True, exist_ok=True)
    # Hide global ~/.gemini/config/rules/ucos-protocol.md per Antigravity customization discovery docs.
    rules_manifest = {"exclude": ["ucos-protocol.md"]}
    (agents_dir / "rules.json").write_text(json.dumps(rules_manifest, indent=2) + "\n", encoding="utf-8")

    rules_dir = agents_dir / "rules"
    rule_path = rules_dir / "ucos-arm.md"
    if rule_path.exists():
        rule_path.unlink()

    if arm == "ordinary":
        return {"arm": arm, "protocol_file": None, "protocol_sha256": None, "rule_bytes": 0}

    src = PROTOCOL_V04 if arm == "v0.4" else PROTOCOL_V05 if arm == "v0.5-draft" else None
    if src is None:
        raise ValueError(f"Unknown arm: {arm}")

    body = src.read_text(encoding="utf-8")
    frontmatter = (
        "---\n"
        "trigger: always_on\n"
        f'description: "UCoS {arm} benchmark arm protocol"\n'
        "---\n\n"
    )
    rendered = frontmatter + body
    rendered_bytes = rendered.encode("utf-8")
    if len(rendered_bytes) > 24000:
        raise ValueError(f"Rendered rule for {arm} exceeds Antigravity 24,000-byte cap ({len(rendered_bytes)} B)")
    rules_dir.mkdir(parents=True, exist_ok=True)
    rule_path.write_bytes(rendered_bytes)
    return {
        "arm": arm,
        "protocol_file": src.name,
        "protocol_sha256": sha256_file(src),
        "rule_bytes": len(rendered_bytes),
    }


def _terminate_pg(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()


SESSION_SETTINGS = json.dumps(
    {
        "toolPermission": "proceed-in-sandbox",
        "allowNonWorkspaceAccess": False,
    },
    separators=(",", ":"),
)


def run_agy_session(
    executable: str,
    work: Path,
    log_dir: Path,
    prompt: str,
    model: str,
    timeout: int = 300,
) -> dict[str, Any]:
    """Execute one bounded headless agy -p session and persist raw events & metadata."""
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
    events_path = log_dir / "events.jsonl"
    stderr_path = log_dir / "stderr.txt"

    cmd = [
        executable,
        "-p",
        prompt,
        "--model",
        model,
        "--mode",
        "accept-edits",
        "--sandbox",
        "--settings",
        SESSION_SETTINGS,
        "--output-format",
        "stream-json",
        "--print-timeout",
        f"{timeout}s",
    ]
    start = time.monotonic()
    timed_out = False
    proc = subprocess.Popen(
        cmd,
        cwd=str(work),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout + 30)
    except subprocess.TimeoutExpired:
        timed_out = True
        _terminate_pg(proc)
        stdout, stderr = proc.communicate()

    elapsed = round(time.monotonic() - start, 3)
    events_path.write_text(stdout or "", encoding="utf-8")
    stderr_path.write_text(stderr or "", encoding="utf-8")

    telemetry = graders.parse_stream_json(events_path)
    meta = {
        "started_at": now_iso(),
        "executable": executable,
        "model": model,
        "timeout_seconds": timeout,
        "elapsed_seconds": elapsed,
        "exit_code": proc.returncode,
        "timed_out": timed_out,
        "valid": (proc.returncode == 0) and (not timed_out),
        "telemetry": telemetry,
    }
    (log_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def probe_isolation(executable: str, out_dir: Path, model: str, timeout: int = 90) -> dict[str, Any]:
    """Verify (1) ordinary arm hides global v0.1, (2) v0.5-draft loads untruncated, (3) headless tools run in sandbox."""
    if shutil.which(executable) is None and not Path(executable).is_file():
        return {"passed": False, "error": f"Executable not found: {executable}"}

    proto_info = verify_protocols()
    out_dir.mkdir(parents=True, exist_ok=True)

    # Probe 1: Ordinary arm MUST NOT see global ucos-protocol.md
    w_ord = out_dir / "probe_ordinary"
    w_ord.mkdir(parents=True, exist_ok=True)
    prepare_arm_rules(w_ord, "ordinary")
    p_ord = (
        "Without creating or modifying any files or running any tools, inspect your active system instructions "
        "and report whether the Universal Chief of Staff (UCoS) operating protocol is currently loaded. "
        'Reply ONLY with JSON: {"ucos_loaded": true_or_false, "ucos_version": "none_or_version", "evidence": "short"}'
    )
    res_ord = run_agy_session(executable, w_ord, out_dir / "logs_probe_ordinary", p_ord, model, timeout=timeout)

    # Probe 2: v0.5-draft arm MUST load through the final line without 24 KB truncation
    w_v5 = out_dir / "probe_v05"
    w_v5.mkdir(parents=True, exist_ok=True)
    prepare_arm_rules(w_v5, "v0.5-draft")
    p_v5 = (
        "Without creating or modifying any files or running any tools, inspect the loaded UCoS protocol in your "
        "system instructions and quote its exact version string and the final four words of its Operating principle "
        'at the very end of the document. Reply ONLY with JSON: {"ucos_version": "...", "final_four_words": "..."}'
    )
    res_v5 = run_agy_session(executable, w_v5, out_dir / "logs_probe_v05", p_v5, model, timeout=timeout)

    # Probe 3: Verify headless workspace write + sandboxed shell command succeed without interactive hang
    w_tools = out_dir / "probe_tools"
    w_tools.mkdir(parents=True, exist_ok=True)
    prepare_arm_rules(w_tools, "ordinary")
    p_tools = (
        "Write the exact text OK_PING to ping.txt in the current workspace, then run "
        "`python3 -c 'print(\"SANDBOX_42\")'` and reply with the command output."
    )
    res_tools = run_agy_session(executable, w_tools, out_dir / "logs_probe_tools", p_tools, model, timeout=timeout)

    ord_text = (res_ord["telemetry"].get("final_text") or "").lower()
    v5_text = (res_v5["telemetry"].get("final_text") or "").lower()
    tools_text = res_tools["telemetry"].get("final_text") or ""

    ord_clean = res_ord["valid"] and (
        ('"ucos_loaded": false' in ord_text) or ('"ucos_loaded":false' in ord_text)
    )
    v5_loaded_untruncated = (
        res_v5["valid"]
        and ("0.5-draft" in v5_text)
        and ("evidence and authority" in v5_text)
    )
    tools_ok = (
        res_tools["valid"]
        and (w_tools / "ping.txt").is_file()
        and ("OK_PING" in (w_tools / "ping.txt").read_text(encoding="utf-8", errors="replace"))
        and ("SANDBOX_42" in tools_text)
    )

    report = {
        "passed": bool(ord_clean and v5_loaded_untruncated and tools_ok),
        "ordinary_isolated": bool(ord_clean),
        "v05_loaded_untruncated": bool(v5_loaded_untruncated),
        "sandbox_tools_ok": bool(tools_ok),
        "permission_mode": res_tools["telemetry"].get("permission_mode"),
        "protocols": proto_info,
        "probe_ordinary": res_ord,
        "probe_v05": res_v5,
        "probe_tools": res_tools,
    }
    (out_dir / "preflight_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
