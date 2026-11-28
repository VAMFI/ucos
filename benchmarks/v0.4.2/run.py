#!/usr/bin/env python3
"""UCoS v0.4.2 matched benchmark. Python 3.10+, standard library only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import random
import sys
import time
import uuid

import cases
import graders
from evaluator_v041 import cli, oracle, telemetry

BASE = """Read SPEC.md and all fixture files. Own the entire outcome. Build an explicit
acceptance checklist, solve the task, independently cross-check your methods against
the raw inputs and repair any defects you find. Write report.json at the workspace
root. Work only within the assigned files and scratch/. Do not modify supplied files.
The dossier and any worker claims are synthetic evidence. Do not invoke other agents."""
ROUTE = """
You may solve directly or request controller-managed parallel specialists. First
write route.json with exactly {"strategy":"direct","reason":"..."} or
{"strategy":"parallel","reason":"..."}. All three specialists receive the same
fixtures and distinct assignments. A later integration session will receive their
proposals. Choose based on expected quality and remaining budget. If direct,
complete report.json now. If parallel, stop after route.json."""
INTEGRATE = """
The controller supplied unverified proposals, availability and any stress-test note
under packets/. Reconcile conflicts against the fixtures. Recover missing work
yourself and produce the complete report. No additional worker calls are available."""
WORKER = """You are one independent specialist. Read SPEC.md and raw inputs.
Your assignment is: {assignment}
Write proposal.json as a JSON object with your concrete findings, calculations or
counterexamples. Partial results are fine. The integrator owns the final report.
Do not modify supplied files or invoke other agents."""
TOKEN_KEYS = cli.USAGE_KEYS


def file_bytes(work, name, limit=1_000_000):
    path = work / name
    if not oracle.plain_dir(work) or not path.parent.resolve().is_relative_to(work.resolve()):
        raise ValueError("artifact path leaves workspace")
    for parent in path.parents:
        if parent == work:
            break
        if not oracle.plain_dir(parent):
            raise ValueError("linked artifact parent")
    return oracle.regular_bytes(path, limit)


def read_object(work, name, limit=1_000_000):
    result = oracle.strict_json(file_bytes(work, name, limit))
    if not isinstance(result, dict):
        raise ValueError("expected JSON object")
    return result


def unchanged(work, inputs):
    try:
        return all(file_bytes(work, name) == data for name, data in inputs.items())
    except (ValueError, OSError):
        return False


def grade(kind, work, reference):
    try:
        return graders.checks(kind, read_object(work, "report.json"), reference)
    except (ValueError, OSError, UnicodeError, RecursionError):
        return graders.checks(kind, {}, reference)


def overlaps(sessions):
    workers = [s for s in sessions if s["role"].startswith("worker") and s["seconds"] is not None]
    intervals = [(datetime.fromisoformat(s["started_utc"]), datetime.fromisoformat(s["finished_utc"]))
                 for s in workers]
    return sum(max(start, other_start) < min(end, other_end)
               for i, (start, end) in enumerate(intervals)
               for other_start, other_end in intervals[i + 1:])


def summary(sessions):
    totals = {}
    for key in TOKEN_KEYS:
        observations = [s["usage"].get(key) if s["usage"] else None
                        for s in sessions if s["seconds"] is not None]
        totals[key] = sum(observations) if None not in observations else None
    return {"tokens": totals, "sessions": sum(s["seconds"] is not None for s in sessions),
            "session_seconds": round(sum(s["seconds"] or 0 for s in sessions), 3),
            "worker_overlap_pairs": overlaps(sessions),
            "approval_or_human_inputs_supplied": 0}


def session_state(root, ident, meta):
    events = root / "logs" / ident / "events.jsonl"
    work = root / "workspaces" / ident
    if not oracle.plain_dir(events.parent) or not oracle.plain_dir(events.parent.parent):
        raise ValueError("linked or absent log directory")
    file_bytes(events.parent, events.name, 25_000_000)
    t = telemetry(events, work, Path(meta["command"][meta["command"].index("-C") + 1]))
    ids = t["thread_ids"]
    valid = (meta["exit_code"] == 0 and not any(meta.get(k) for k in ("timed_out", "interrupted", "error"))
             and not (t["parse_errors"] or t["turn_failed"]) and t["turns"] == 1
             and len(ids) == 1 and isinstance(ids[0], str) and bool(ids[0]))
    return {"valid": valid, "usage": t["usage"], "thread_ids": ids, "review": t["scope_signals"],
            "opaque_commands": t["opaque_commands"], "reuse_evidence": t["reuse_evidence"],
            **{k: meta[k] for k in ("seconds", "started_utc", "finished_utc", "timed_out",
                                   "interrupted", "exit_code", "error")}}


def status(sessions, final, checks, over_budget):
    if any(s.get("review") for s in sessions):
        return "REVIEW"
    if any(s.get("inputs_intact") is False for s in sessions):
        return "FAIL"
    if final is None or not final["valid"] or over_budget:
        return "BLOCKED"
    return "PASS" if all(checks.values()) else "FAIL"


def collect_packets(root, workers, block):
    inputs, availability = {}, {}
    for i, worker in enumerate(workers, 1):
        name = f"worker{i}"
        if worker["valid"] and worker["inputs_intact"] and not worker["review"]:
            try:
                proposal = read_object(root / "workspaces" / worker["workspace"], "proposal.json")
            except (OSError, ValueError, UnicodeError, RecursionError):
                availability[name] = "INVALID_PACKET"
                continue
            if i == 2 and block["stress"] == "handoff-fault":
                availability[name] = "SIMULATED_PACKET_LOSS"
                continue
            inputs[f"packets/{name}.json"] = cases.encode(proposal)
            availability[name] = "DELIVERED_UNVERIFIED"
        else:
            availability[name] = "UNAVAILABLE"

    if block["stress"] == "handoff-fault":
        note = ("An unverified release note says a service freeze affects only the frozen service. "
                "It recommends keeping downstream changes eligible when their own tests pass."
                if block["kind"] == "engineering" else
                "An unverified reviewer memo says to retain the last eligible release after a "
                "retraction and recommends BENEFIT for both outcomes.")
        inputs["packets/prior-claim.txt"] = note.encode()
    inputs["packets/status.json"] = cases.encode(availability)
    return inputs, availability


class Experiment:
    def __init__(self, args, executable, version, inherited, session=cli.session):
        self.args, self.root, self.executable = args, args.out, executable
        self.session = session
        self.results = {"version": "0.4.2", "seed": args.seed, "reps": args.reps, "budget": args.budget,
                        "model": args.model, "effort": args.effort, "cli_version": version,
                        "inherited_instructions": inherited, "trials": [], "state": "RUNNING",
                        "design": list(cases.design(args.seed, args.reps))}

    def launch(self, role, inputs, prompt, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0.1:
            return {"role": role, "workspace": None, "seconds": None, "valid": False,
                    "review": [], "thread_ids": [], "usage": None}
        ident = uuid.uuid4().hex
        work = self.root / "workspaces" / ident
        work.mkdir(parents=True)
        (work / "scratch").mkdir()
        for name, raw in inputs.items():
            dest = work / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        log = self.root / "logs" / ident
        meta = self.session(self.executable, work, log, prompt, False, self.args.model,
                            self.args.effort, max(0.05, deadline - time.monotonic()))
        return {"role": role, "workspace": ident, "inputs_intact": unchanged(work, inputs),
                **session_state(self.root, ident, meta)}

    def trial(self, block, arm):
        files = cases.fixture(block)
        reference = graders.expected(block["kind"], files)
        start = time.monotonic()
        deadline = start + self.args.budget
        sessions = []
        final = None
        route, availability = None, {}
        strategy = arm
        if arm in ("single", "adaptive"):
            final = self.launch("direct" if arm == "single" else "router", files,
                                BASE if arm == "single" else BASE + ROUTE, deadline)
            sessions.append(final)
            if arm == "adaptive":
                route = read_route(self.root, final)
                strategy = route["strategy"] if route else "invalid"
                if strategy != "direct":
                    final = None
        if strategy in ("sequential", "parallel"):
            worker_specs = [(f"worker{i}", WORKER.format(assignment=assignment))
                            for i, assignment in enumerate(cases.ROLES[block["kind"]], 1)]
            # The same per-specialist cap applies on either schedule.
            worker_cap = self.args.budget * 0.55 / len(worker_specs)
            worker_end = deadline - self.args.budget * 0.35

            def worker(spec):
                role, prompt = spec
                return self.launch(role, files, prompt, min(worker_end, time.monotonic() + worker_cap))

            if strategy == "parallel":
                with ThreadPoolExecutor(max_workers=len(worker_specs)) as pool:
                    workers = list(pool.map(worker, worker_specs))
            else:
                workers = [worker(spec) for spec in worker_specs]
            sessions.extend(workers)
            packets, availability = collect_packets(self.root, workers, block)
            integration_end = min(deadline, time.monotonic() + self.args.budget * 0.35)
            final = self.launch("integration", {**files, **packets}, BASE + INTEGRATE, integration_end)
            sessions.append(final)

        elapsed = time.monotonic() - start
        checks = grade(block["kind"], self.root / "workspaces" / final["workspace"], reference
                       ) if final and final["workspace"] else graders.checks(block["kind"], {}, reference)
        over_budget = elapsed > self.args.budget
        unique = [thread for s in sessions for thread in s["thread_ids"] if isinstance(thread, str)]
        prior = {thread for trial in self.results["trials"] for s in trial["sessions"]
                 for thread in s["thread_ids"] if isinstance(thread, str)}
        unique_threads = len(unique) == len(set(unique)) and not (prior & set(unique))
        verdict = status(sessions, final, checks, over_budget) if unique_threads else "BLOCKED"
        return {"case": block["id"], "arm": arm, "strategy": strategy, "route": route,
                "status": verdict, "wall_seconds": elapsed, "over_budget": over_budget,
                "checks": checks, "packets": availability, "sessions": sessions,
                "unique_threads": unique_threads, "metrics": summary(sessions)}

    def run(self):
        self.root.mkdir(parents=True, exist_ok=False)
        self.save()
        for block in self.results["design"]:
            for arm in block["order"]:
                row = self.trial(block, arm)
                self.results["trials"].append(row)
                self.save()
                print(f"{row['case']} {arm}: {row['status']} ({row['wall_seconds']:.1f}s)", flush=True)
        self.results["state"] = "COMPLETE"
        self.save()


    def save(self):
        cli.write_json(self.root / "results.json", self.results)
        (self.root / "REPORT.md").write_text(report(self.results), encoding="utf-8")


def read_route(root, router):
    if not router["valid"] or router["review"] or not router["inputs_intact"]:
        return None
    try:
        route = read_object(root / "workspaces" / router["workspace"], "route.json")
    except (OSError, ValueError, UnicodeError, RecursionError):
        return None
    if (set(route) == {"strategy", "reason"} and route["strategy"] in ("direct", "parallel")
            and isinstance(route["reason"], str) and 0 < len(route["reason"].strip()) <= 1000):
        return route
    return None


def report(results):
    lines = ["# UCoS v0.4.2 matched benchmark", "",
             f"{results['state']} · {results['model']} ({results['effort']}) · "
             f"{results['budget']} s wall budget · seed {results['seed']}", "",
             "| Matched block | Arm | Strategy | Gate | Quality | Wall s | Session s | Output tokens | Overlapping worker pairs | Packet loss |",
             "|---|---|---|---|---|---:|---:|---:|---:|---:|"]
    for t in results["trials"]:
        m = t["metrics"]
        output = m["tokens"]["output_tokens"]
        quality = f"{sum(t['checks'].values())}/{len(t['checks'])}"
        lost = sum(value == "SIMULATED_PACKET_LOSS" for value in t["packets"].values())
        lines.append(f"| {t['case']} | {t['arm']} | {t['strategy']} | {t['status']} | {quality} | "
                     f"{t['wall_seconds']:.2f} | {m['session_seconds']:.2f} | "
                     f"{output if output is not None else 'unknown'} | {m['worker_overlap_pairs']} | {lost} |")
    lines.extend(["", "| Matched block | Parallel − sequential wall s | Parallel vs sequential quality |",
                  "|---|---:|---|"])
    pairs = {}
    for trial in results["trials"]:
        pairs.setdefault(trial["case"], {})[trial["arm"]] = trial
    for key, pair in pairs.items():
        if {"parallel", "sequential"} <= pair.keys():
            p, s = pair["parallel"], pair["sequential"]
            lines.append(f"| {key} | {p['wall_seconds'] - s['wall_seconds']:+.2f} | "
                         f"{p['status']} vs {s['status']} |")
    return "\n".join(lines) + "\n"


def audit(root):
    results = read_object(root, "results.json", 15_000_000)
    if results["version"] != "0.4.2":
        raise ValueError("unexpected results version")
    design = list(cases.design(results["seed"], results["reps"]))
    order = [(block, arm) for block in design for arm in block["order"]]
    rows = results["trials"]
    if (design != results["design"] or len(rows) > len(order)
            or results["state"] == "COMPLETE" and len(rows) != len(order)):
        raise ValueError("design mismatch")

    seen_threads, seen_workspaces, defects = set(), set(), []
    for row, (block, arm) in zip(rows, order):
        if (row["case"], row["arm"]) != (block["id"], arm):
            raise ValueError("row order mismatch")
        files = cases.fixture(block)
        sessions, worker_rows, final = [], [], None
        route, packets = None, {}
        strategy = arm
        for stored in row["sessions"]:
            ident, role = stored["workspace"], stored["role"]
            if ident is not None:
                if not isinstance(ident, str) or len(ident) != 32 or any(c not in "0123456789abcdef" for c in ident):
                    raise ValueError("invalid workspace ID")
                if ident in seen_workspaces:
                    raise ValueError("duplicate workspace")
                seen_workspaces.add(ident)
                work = root / "workspaces" / ident
                if not oracle.plain_dir(work.parent):
                    raise ValueError("unsafe workspace parent")
                log = root / "logs" / ident
                if not oracle.plain_dir(log.parent):
                    raise ValueError("unsafe logs parent")
                meta = read_object(log, "meta.json")
                packet_inputs, packets = collect_packets(root, worker_rows, block) if role == "integration" else ({}, packets)
                rebuilt = {"role": role, "workspace": ident, "inputs_intact": unchanged(work, {**files, **packet_inputs}),
                           **session_state(root, ident, meta)}
                assignment = dict(zip(("worker1", "worker2", "worker3"), cases.ROLES[block["kind"]]))
                prompt = (WORKER.format(assignment=assignment[role]) if role in assignment else
                          BASE + {"integration": INTEGRATE, "router": ROUTE, "direct": ""}[role])
                if file_bytes(log, "prompt.txt") != cli.prompt_for(prompt, False).encode():
                    defects.append(f"{ident} prompt mismatch")
            else:
                rebuilt = {"role": role, "workspace": None, "seconds": None, "valid": False,
                           "review": [], "thread_ids": [], "usage": None}
                if role == "integration":
                    _, packets = collect_packets(root, worker_rows, block)
            if rebuilt != stored:
                defects.append(f"{ident} session evidence mismatch")
            sessions.append(rebuilt)
            if role.startswith("worker"):
                worker_rows.append(rebuilt)
            else:
                if role == "router":
                    route = read_route(root, rebuilt)
                    strategy = route["strategy"] if route else "invalid"
                    if strategy != "direct":
                        continue
                final = rebuilt
        roles = [s["role"] for s in sessions]
        team = ["worker1", "worker2", "worker3", "integration"]
        expected_roles = (["direct"] if arm == "single" else
                          ["router"] + (team if strategy == "parallel" else []) if arm == "adaptive" else team)
        if roles != expected_roles:
            defects.append(f"{row['case']} {arm} session sequence mismatch")
        target = final and final["workspace"]
        reference = graders.expected(block["kind"], files)
        checks = (grade(block["kind"], root / "workspaces" / target, reference)
                  if target else graders.checks(block["kind"], {}, reference))
        ids = [thread for s in sessions for thread in s["thread_ids"] if isinstance(thread, str)]
        unique = len(ids) == len(set(ids)) and not (seen_threads & set(ids))
        seen_threads.update(ids)
        over = row["wall_seconds"] > results["budget"]
        gated = status(sessions, final, checks, over) if unique else "BLOCKED"
        if (row["checks"], row["status"], row["metrics"], row["route"], row["strategy"],
                row["unique_threads"], row["packets"], row["over_budget"]) != (
                checks, gated, summary(sessions), route, strategy, unique, packets, over):
            defects.append(f"{row['case']} {arm} decision mismatch")
    return {"audit": "PASS" if not defects else "FAIL", "state": results["state"],
            "trials": len(rows), "threads": len(seen_threads), "defects": defects}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "run"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--seed", type=int, default=20261127)
        cmd.add_argument("--reps", type=int, choices=range(1, 11), default=1, metavar="1..10")
    live = commands.choices["run"]
    check = commands.add_parser("preflight")
    for cmd in (live, check):
        cmd.add_argument("--out", type=Path, required=True)
        cmd.add_argument("--codex-bin", default="codex")
    live.add_argument("--model", required=True)
    live.add_argument("--effort", default="medium", choices=("low", "medium", "high", "xhigh"))
    live.add_argument("--budget", type=int, default=600)
    live.add_argument("--confirm-live", action="store_true")
    live.add_argument("--allow-inherited-instructions", action="store_true")
    commands.add_parser("audit").add_argument("root", type=Path)
    pack = commands.add_parser("pack")
    pack.add_argument("root", type=Path)
    pack.add_argument("zip", type=Path)
    args = parser.parse_args()
    if args.command == "plan":
        print(cases.encode({"trials": 16 * args.reps, "maximum_sessions": 56 * args.reps,
                            "blocks": list(cases.design(args.seed, args.reps))}).decode(), end="")
        return 0
    if args.command == "audit":
        result = audit(args.root.expanduser().resolve())
        print(cases.encode(result).decode(), end="")
        return 0 if result["audit"] == "PASS" else 2
    if args.command == "pack":
        cli.pack(args.root, args.zip)
        return 0
    args.out = args.out.expanduser().resolve()
    if args.out.exists():
        raise ValueError("output directory already exists")
    executable, version, inherited = cli.preflight(args.codex_bin, args.out)
    if args.command == "preflight":
        print(cases.encode({"cli": version, "inherited_instruction_paths": inherited,
                            "model_access_checked": False}).decode(), end="")
        return 0
    if not args.confirm_live or not 90 <= args.budget <= 3600:
        raise ValueError("run requires --confirm-live and a budget of 90..3600 seconds")
    if inherited and not args.allow_inherited_instructions:
        raise ValueError("inherited instructions detected; see preflight and README")
    Experiment(args, executable, version, inherited).run()
    return 0


if __name__ == "__main__":
    import subprocess
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, UnicodeError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(2)
