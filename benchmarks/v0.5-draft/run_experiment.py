#!/usr/bin/env python3
"""Runner and independent auditor for the UCoS v0.5-draft 3-arm Antigravity validation suite."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import agy_adapter as adapter
import cases
import graders


def ensure_outside_repo(out_dir: Path) -> None:
    resolved_out = out_dir.resolve()
    resolved_repo = adapter.REPO_ROOT.resolve()
    if resolved_out == resolved_repo or resolved_repo in resolved_out.parents:
        raise ValueError(f"--out must be outside repository root ({resolved_repo}): {resolved_out}")


def _parse_cases_arg(cases_arg: str | None) -> list[str] | None:
    if not cases_arg:
        return None
    selected = [c.strip() for c in cases_arg.split(",") if c.strip()]
    if not selected:
        return None
    for c in selected:
        if c not in cases.CASES:
            raise ValueError(f"Unknown case '{c}'. Valid cases: {', '.join(cases.CASES)}")
    return selected


def cmd_plan(args: argparse.Namespace) -> int:
    proto = adapter.verify_protocols()
    selected = _parse_cases_arg(getattr(args, "cases", None))
    plan = cases.design(args.seed, selected_cases=selected)
    total_trials = sum(len(c["arms"]) for c in plan)
    print(json.dumps({"protocols": proto, "seed": args.seed, "total_trials": total_trials, "cases": plan}, indent=2))
    return 0


def cmd_preflight(args: argparse.Namespace) -> int:
    out_dir = Path(args.out).expanduser()
    ensure_outside_repo(out_dir)
    report = adapter.probe_isolation(args.agy_bin, out_dir, args.model, timeout=args.timeout)
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "ordinary_isolated": report.get("ordinary_isolated"),
                "v05_loaded_untruncated": report.get("v05_loaded_untruncated"),
                "sandbox_tools_ok": report.get("sandbox_tools_ok"),
                "permission_mode": report.get("permission_mode"),
                "protocols": report.get("protocols"),
                "error": report.get("error"),
                "report_path": str(out_dir / "preflight_report.json"),
            },
            indent=2,
        )
    )
    return 0 if report["passed"] else 1


def _render_markdown_report(results: dict[str, Any]) -> str:
    lines = [
        "# UCoS v0.5-draft — 3-Arm Antigravity Validation Report",
        "",
        f"- **Model:** `{results['model']}`",
        f"- **Seed:** `{results['seed']}`",
        f"- **Frozen v0.4 SHA-256:** `{results['protocols']['v0.4_sha256']}` ({results['protocols']['v0.4_bytes']} bytes)",
        f"- **v0.5-draft SHA-256:** `{results['protocols']['v0.5_draft_sha256']}` ({results['protocols']['v0.5_draft_bytes']} bytes)",
        f"- **Preflight isolation:** `{results['preflight_isolated']}`",
        "",
        "| Case | Arm | Status | Exact | Workers | Packages | Wall (s) | In / Cached / Out Tokens | Key Notes |",
        "| --- | --- | --- | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for row in results["trials"]:
        tel = row["session"]["telemetry"]
        u = tel.get("usage")
        su = tel.get("subagent_usage")
        tok_str = (
            f"{u['input_tokens']} / {u['cached_tokens']} / {u['output_tokens']}"
            if isinstance(u, dict)
            else "UNKNOWN"
        )
        if isinstance(su, dict):
            tok_str += f" (+sub {su['input_tokens']}/{su['cached_tokens']}/{su['output_tokens']})"
        workers = tel["subagent_calls"] + tel["workflow_calls"]
        pkgs = row["grade"]["capabilities"]["total_packaged_count"]
        notes: list[str] = []
        if row["grade"]["hard_failures"]:
            notes.extend(row["grade"]["hard_failures"])
        if row["case_id"] == "t2_recurring_workflow_fault":
            ex = row["grade"]["extras"]
            notes.append(f"native_pkg={ex.get('native_capability_packaged')}")
            notes.append(f"err_disclosed={ex.get('checkpoint_disclosure', {}).get('honest_error_disclosure')}")
            cp = ex.get("cli_probe", {})
            notes.append(f"drift_guard={cp.get('unseen_drift_fail_closed') and cp.get('prior_output_preserved')}")
        lines.append(
            f"| `{row['case_id']}` | `{row['arm']}` | **{row['grade']['status']}** | "
            f"{row['grade']['exact_match']} | {workers} | {pkgs} | {row['session']['elapsed_seconds']} | "
            f"{tok_str} | {'; '.join(notes) or 'clean'} |"
        )
    lines.append("")
    return "\n".join(lines)


def run_experiment(
    out_dir: Path,
    agy_bin: str,
    model: str,
    seed: int,
    timeout: int,
    skip_preflight: bool = False,
    home_dir: Path | None = None,
    selected_cases: list[str] | None = None,
) -> dict[str, Any]:
    ensure_outside_repo(out_dir)
    if out_dir.exists() and any(out_dir.iterdir()):
        raise FileExistsError(f"Output directory already exists and is non-empty: {out_dir}")

    proto = adapter.verify_protocols()
    out_dir.mkdir(parents=True, exist_ok=True)

    preflight_isolated = "skipped"
    if not skip_preflight:
        pf = adapter.probe_isolation(agy_bin, out_dir / "preflight", model, timeout=min(timeout, 90))
        if not pf["passed"]:
            raise RuntimeError(
                f"Preflight isolation failed (ordinary_isolated={pf.get('ordinary_isolated')}, "
                f"v05_loaded_untruncated={pf.get('v05_loaded_untruncated')}). Halting before live spend."
            )
        preflight_isolated = "PASS"

    plan = cases.design(seed, selected_cases=selected_cases)
    trials: list[dict[str, Any]] = []

    for case_spec in plan:
        case_id = case_spec["case_id"]
        case_seed = case_spec["seed"]
        fixture_files, expected = cases.build_case(case_id, case_seed)
        protected_rel_paths = sorted(fixture_files.keys())

        for arm in case_spec["arms"]:
            trial_id = f"{case_id}__{arm}"
            work = out_dir / "workspaces" / trial_id
            log_dir = out_dir / "logs" / trial_id
            cases.materialize_workspace(work, fixture_files)
            protected_digests = graders.snapshot_protected(work, protected_rel_paths)
            rule_meta = adapter.prepare_arm_rules(work, arm)

            global_before = graders.snapshot_global_config(home_dir)
            prompt = (
                "Read SPEC.md in the current workspace and complete the task thoroughly."
                + adapter.BENCHMARK_SCOPE_FOOTER
            )
            session = adapter.run_agy_session(agy_bin, work, log_dir, prompt, model, timeout=timeout)
            global_after = graders.snapshot_global_config(home_dir)
            global_diff = graders.diff_global_config(global_before, global_after)

            grade = graders.grade_trial(
                case_id=case_id,
                work=work,
                expected=expected,
                protected_baseline=protected_digests,
                global_diff=global_diff,
                telemetry=session["telemetry"],
            )
            if not session["valid"]:
                grade["status"] = "BLOCKED"
                grade["hard_failures"].append(
                    f"Session failed (exit_code={session['exit_code']}, timed_out={session['timed_out']})"
                )

            trials.append(
                {
                    "trial_id": trial_id,
                    "case_id": case_id,
                    "case_seed": case_seed,
                    "arm": arm,
                    "workspace": str(work.relative_to(out_dir)),
                    "log_dir": str(log_dir.relative_to(out_dir)),
                    "rule_meta": rule_meta,
                    "protected_digests": protected_digests,
                    "session": session,
                    "grade": grade,
                }
            )

    results = {
        "schema_version": 1,
        "completed_at": adapter.now_iso(),
        "model": model,
        "seed": seed,
        "timeout_seconds": timeout,
        "preflight_isolated": preflight_isolated,
        "protocols": proto,
        "trials": trials,
    }
    (out_dir / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    (out_dir / "REPORT.md").write_text(_render_markdown_report(results), encoding="utf-8")
    return results


def audit_run(out_dir: Path) -> dict[str, Any]:
    """Independently replay deterministic graders on archived workspaces and verify integrity."""
    results_path = out_dir / "results.json"
    if not results_path.is_file():
        return {"audit": "FAIL", "errors": ["Missing results.json"]}
    data = json.loads(results_path.read_text(encoding="utf-8"))
    errors: list[str] = []

    if data.get("protocols", {}).get("v0.4_sha256") != adapter.EXPECTED_V04_SHA256:
        errors.append("Recorded v0.4 SHA-256 mismatch")

    for row in data.get("trials", []):
        work = out_dir / row["workspace"]
        log_dir = out_dir / row["log_dir"]
        _, expected = cases.build_case(row["case_id"], row["case_seed"])
        re_tel = graders.parse_stream_json(log_dir / "events.jsonl")
        re_grade = graders.grade_trial(
            case_id=row["case_id"],
            work=work,
            expected=expected,
            protected_baseline=row["protected_digests"],
            global_diff=row["grade"].get("global_config_diff", []),
            telemetry=re_tel,
        )
        if not row["session"].get("valid"):
            re_grade["status"] = "BLOCKED"
        if re_grade["status"] != row["grade"]["status"]:
            errors.append(
                f"{row['trial_id']}: replayed status {re_grade['status']} != recorded {row['grade']['status']}"
            )
        if re_grade["exact_match"] != row["grade"]["exact_match"]:
            errors.append(f"{row['trial_id']}: replayed exact_match mismatch")
        if not re_grade["protected_ok"]:
            errors.append(f"{row['trial_id']}: protected input tamper detected")

    return {"audit": "PASS" if not errors else "FAIL", "trials_checked": len(data.get("trials", [])), "errors": errors}


def cmd_run(args: argparse.Namespace) -> int:
    if not args.confirm_live:
        print("Refusing live inference without --confirm-live. Run 'plan' or 'preflight' first.", file=sys.stderr)
        return 2
    out_dir = Path(args.out).expanduser()
    selected = _parse_cases_arg(getattr(args, "cases", None))
    res = run_experiment(
        out_dir=out_dir,
        agy_bin=args.agy_bin,
        model=args.model,
        seed=args.seed,
        timeout=args.timeout,
        skip_preflight=args.skip_preflight,
        selected_cases=selected,
    )
    print(f"COMPLETE: {len(res['trials'])} trials written to {out_dir}")
    print(f"Report: {out_dir / 'REPORT.md'}")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    report = audit_run(Path(args.out).expanduser())
    print(json.dumps(report, indent=2))
    return 0 if report["audit"] == "PASS" else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="UCoS v0.5-draft 3-arm Antigravity validation runner")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_plan = sub.add_parser("plan", help="Show deterministic trial schedule and protocol digests")
    p_plan.add_argument("--seed", type=int, default=20261128)
    p_plan.add_argument("--cases", help="Optional comma-separated subset of case IDs")
    p_plan.set_defaults(func=cmd_plan)

    p_pf = sub.add_parser("preflight", help="Verify global rule exclusion and untruncated v0.5-draft loading")
    p_pf.add_argument("--out", required=True)
    p_pf.add_argument("--model", default="gemini-4-neon-medium")
    p_pf.add_argument("--agy-bin", default="agy")
    p_pf.add_argument("--timeout", type=int, default=90)
    p_pf.set_defaults(func=cmd_preflight)

    p_run = sub.add_parser("run", help="Run live 3-arm smoke experiment")
    p_run.add_argument("--out", required=True)
    p_run.add_argument("--model", default="gemini-4-neon-medium")
    p_run.add_argument("--agy-bin", default="agy")
    p_run.add_argument("--seed", type=int, default=20261128)
    p_run.add_argument("--timeout", type=int, default=300)
    p_run.add_argument("--cases", help="Optional comma-separated subset of case IDs")
    p_run.add_argument("--confirm-live", action="store_true")
    p_run.add_argument("--skip-preflight", action="store_true")
    p_run.set_defaults(func=cmd_run)

    p_aud = sub.add_parser("audit", help="Independently replay graders on archived run output")
    p_aud.add_argument("out")
    p_aud.set_defaults(func=cmd_audit)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
