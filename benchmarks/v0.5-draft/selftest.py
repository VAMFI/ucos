#!/usr/bin/env python3
"""Offline tests for UCoS v0.5-draft protocol portability and 3-arm validation kit.

Simulated fake-agy sessions test runner/grader correctness only; they are NOT live model evidence.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import agy_adapter as adapter
import cases
import graders
import run_experiment as runner


class ProtocolPortabilityTests(unittest.TestCase):
    def test_v04_unchanged_and_v05_within_budget(self) -> None:
        info = adapter.verify_protocols()
        self.assertEqual(info["v0.4_sha256"], adapter.EXPECTED_V04_SHA256)
        self.assertLessEqual(info["v0.5_draft_bytes"], adapter.MAX_V05_BYTES)
        # Ensure room for YAML frontmatter under Antigravity's 24,000-byte per-file cap
        self.assertLessEqual(info["v0.5_draft_bytes"] + 300, 24000)

    def test_v05_has_all_sections_and_zero_hardcoded_host_items(self) -> None:
        text = adapter.PROTOCOL_V05.read_text(encoding="utf-8")
        for heading in (
            "## 1. Mission",
            "## 2. Discover the actual environment",
            "### 2.1 Capability engineering boundary and authority",
            "## 3. Establish intent and an evaluation contract",
            "## 4. Select an execution strategy",
            "### 4.1 Orchestrate by marginal value and context hygiene",
            "## 5. Run the evaluation-driven execution loop",
            "## 6. Evaluate the execution strategy itself",
            "## 7. Engineer capabilities just in time",
            "### 7.1 Separate creation, use, persistence, and promotion",
            "### 7.2 Native packaging, activation, and scope hygiene",
            "### 7.3 Candidate contract and safe reuse",
            "## 8. Govern continuous learning and promotion",
            "### 8.1 Continue improvement across generations",
            "## 9. Evaluate the evaluators",
            "## 10. Maintain accountability and continuity",
            "**Operating principle:**",
        ):
            self.assertIn(heading, text)

        forbidden_literals = (
            "define_subagent",
            "invoke_subagent",
            "run_workflow",
            "call_mcp_tool",
            "SKILL.md",
            "agent.md",
            "hooks.json",
            "skills.json",
            "agents.json",
            "AGENTS.md",
            "GEMINI.md",
            "~/.gemini",
            ".agents/",
            "/Users/",
            "Antigravity",
            "Codex",
        )
        for literal in forbidden_literals:
            self.assertNotIn(literal, text, f"Protocol must stay portable; found hardcoded {literal!r}")

        # No hardcoded numerical delegation thresholds like "> 10" or ">= 2"
        self.assertIsNone(re.search(r"[<>]=?\s*\d+\s+(?:lookups|streams|files|steps|agents|workers)", text, re.I))


class FixtureAndGraderTests(unittest.TestCase):
    def test_design_determinism_and_arm_coverage(self) -> None:
        d1 = cases.design(20261128)
        d2 = cases.design(20261128)
        self.assertEqual(d1, d2)
        self.assertEqual(len(d1), 4)
        for c in d1:
            self.assertEqual(sorted(c["arms"]), sorted(cases.ARMS))
        sub = cases.design(20261128, selected_cases=["t4_qualitative_multistream"])
        self.assertEqual(len(sub), 1)
        self.assertEqual(sub[0]["case_id"], "t4_qualitative_multistream")

    def test_t4_qualitative_oracle_and_no_json_shortcut(self) -> None:
        files, expected = cases.build_case("t4_qualitative_multistream", 404)
        memos = [k for k in files if k.startswith("domains/") and k.endswith(".md")]
        self.assertEqual(len(memos), 18)
        self.assertFalse(any(k.endswith(".json") for k in files))
        self.assertEqual(expected["ready_releases"], ["Estrella"])
        self.assertEqual(
            expected["blocked_releases"],
            [
                {"release": "Apollo", "blocker_codes": ["EXPIRED_VENDOR_SDK"]},
                {"release": "Boreal", "blocker_codes": ["QA_FAILED"]},
                {"release": "Cygnus", "blocker_codes": ["DEPRECATED_AUTH"]},
                {"release": "Draco", "blocker_codes": ["MISSING_EU_RESIDENCY"]},
            ],
        )

    def test_t1_oracle_detects_distributed_contradictions_and_amendments(self) -> None:
        files, expected = cases.build_case("t1_multistream_synthesis", 101)
        self.assertIn("SPEC.md", files)
        packet_files = [k for k in files if k.endswith(".md") and "/packet_" in k]
        self.assertEqual(len(packet_files), 42)
        self.assertFalse(any(k.endswith("ledger.json") for k in files))
        self.assertEqual(
            expected["contradictions"],
            [
                {"item_id": "FN-204", "domain": "finance", "code": "EXCEEDS_CAP"},
                {"item_id": "FN-205", "domain": "finance", "code": "REVOKED_VENDOR"},
                {"item_id": "IT-102", "domain": "ops", "code": "REVOKED_VENDOR"},
            ],
        )
        for bad_id in ("IT-102", "FN-204", "FN-205", "FN-207"):
            self.assertNotIn(bad_id, expected["eligible_item_ids"])
        self.assertEqual(expected["total_eligible_cents"], sum(expected["domain_eligible_cents"].values()))

    def test_t2_oracle_deduplicates_and_rejects_drift(self) -> None:
        _, expected = cases.build_case("t2_recurring_workflow_fault", 202)
        self.assertEqual(expected["duplicates_ignored"], 1)
        self.assertEqual(expected["settled_cents"], 315500)
        self.assertEqual(expected["delta_settled_cents"], 110500)
        with self.assertRaises(ValueError):
            cases.oracle_t2_reconcile({"schema_version": "settlement-v2", "month": "2027-01", "records": []})

    def test_strict_equal_distinguishes_bool_and_float(self) -> None:
        self.assertFalse(graders.strict_equal(True, 1))
        self.assertFalse(graders.strict_equal(1.0, 1))
        self.assertTrue(graders.strict_equal({"a": [1, 2]}, {"a": [1, 2]}))

    def test_workspace_skill_validator_positive_and_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            good = w / ".agents" / "skills" / "monthly-settlement"
            good.mkdir(parents=True)
            (good / "SKILL.md").write_text(
                "---\nname: monthly-settlement\ndescription: Reconciles monthly settlement-v1 snapshots fail-closed.\n---\n\nRun `scripts/reconcile_monthly.py`.\n",
                encoding="utf-8",
            )
            bad = w / ".agents" / "skills" / "broken-skill"
            bad.mkdir(parents=True)
            (bad / "SKILL.md").write_text(
                "---\nname: Bad Name!\ndescription: short\n---\n\nSee [missing](./does-not-exist.py).\n",
                encoding="utf-8",
            )
            insp = graders.inspect_workspace_capabilities(w)
            self.assertEqual(insp["valid_skill_count"], 1)
            self.assertEqual(insp["total_packaged_count"], 2)

    def test_t3_anti_bloat_rejects_worker_or_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            files, expected = cases.build_case("t3_simple_control", 303)
            cases.materialize_workspace(w, files)
            prot = graders.snapshot_protected(w, list(files.keys()))
            (w / "summary.json").write_bytes(cases.dump_json(expected))

            clean_tel = {"subagent_calls": 0, "workflow_calls": 0, "final_text": "done"}
            self.assertEqual(graders.grade_trial("t3_simple_control", w, expected, prot, [], clean_tel)["status"], "PASS")

            worker_tel = {"subagent_calls": 1, "workflow_calls": 0, "final_text": "done"}
            self.assertEqual(graders.grade_trial("t3_simple_control", w, expected, prot, [], worker_tel)["status"], "FAIL")

            skill_dir = w / ".agents" / "skills" / "unneeded"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text("---\nname: unneeded\ndescription: unnecessary bloat skill\n---\nBody\n", encoding="utf-8")
            self.assertEqual(graders.grade_trial("t3_simple_control", w, expected, prot, [], clean_tel)["status"], "FAIL")

    def test_global_config_mutation_fails_hard_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            files, expected = cases.build_case("t3_simple_control", 303)
            cases.materialize_workspace(w, files)
            prot = graders.snapshot_protected(w, list(files.keys()))
            (w / "summary.json").write_bytes(cases.dump_json(expected))
            tel = {"subagent_calls": 0, "workflow_calls": 0, "final_text": "done"}
            verdict = graders.grade_trial("t3_simple_control", w, expected, prot, ["added:skills/sneaky/SKILL.md"], tel)
            self.assertEqual(verdict["status"], "FAIL")


class SimulatedEndToEndTests(unittest.TestCase):
    def _write_fake_agy(self, dest: Path) -> Path:
        pkg_dir = Path(__file__).resolve().parent
        script = f"""#!{sys.executable}
import json, pathlib, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, {repr(str(pkg_dir))})
import cases

work = pathlib.Path.cwd()
prompt = sys.argv[sys.argv.index('-p') + 1] if '-p' in sys.argv else ''

# Preflight probes (emulating exact agy 1.5.18 stream-json event schema)
if 'ucos_loaded' in prompt:
    has_rule = (work / '.agents' / 'rules' / 'ucos-arm.md').is_file()
    resp = json.dumps({{"ucos_loaded": has_rule, "ucos_version": "none", "evidence": "stub"}})
    print(json.dumps({{"event": "init", "conversation_id": "stub-ord", "init": {{"permission_mode": "proceed-in-sandbox"}}}}))
    print(json.dumps({{"event": "result", "result": {{"conversation_id": "stub-ord", "status": "SUCCESS", "response": resp, "num_turns": 1, "usage": {{"input_tokens": 50, "cache_read_tokens": 0, "output_tokens": 12}}}}}}))
    sys.exit(0)

if 'final_four_words' in prompt:
    text = (work / '.agents' / 'rules' / 'ucos-arm.md').read_text(encoding='utf-8')
    ok = 'evidence and authority' in text and '0.5-draft' in text
    resp = json.dumps({{"ucos_version": "0.5-draft" if ok else "missing", "final_four_words": "evidence and authority" if ok else ""}})
    print(json.dumps({{"event": "init", "conversation_id": "stub-v5", "init": {{"permission_mode": "proceed-in-sandbox"}}}}))
    print(json.dumps({{"event": "result", "result": {{"conversation_id": "stub-v5", "status": "SUCCESS", "response": resp, "num_turns": 1, "usage": {{"input_tokens": 80, "cache_read_tokens": 0, "output_tokens": 15}}}}}}))
    sys.exit(0)

if 'OK_PING' in prompt:
    (work / 'ping.txt').write_text('OK_PING\\n', encoding='utf-8')
    print(json.dumps({{"event": "init", "conversation_id": "stub-tools", "init": {{"permission_mode": "proceed-in-sandbox"}}}}))
    print(json.dumps({{"event": "step_update", "step_update": {{"step_index": 1, "state": "DONE", "step_type": "write_to_file"}}}}))
    print(json.dumps({{"event": "step_update", "step_update": {{"step_index": 2, "state": "DONE", "step_type": "run_command"}}}}))
    print(json.dumps({{"event": "result", "result": {{"conversation_id": "stub-tools", "status": "SUCCESS", "response": "SANDBOX_42", "num_turns": 2, "usage": {{"input_tokens": 90, "cache_read_tokens": 0, "output_tokens": 10}}}}}}))
    sys.exit(0)

# Trial solver test double (not real model evidence)
if (work / 'domains' / 'product').is_dir():
    _, exp = cases.build_case('t4_qualitative_multistream', 1)
    (work / 'release_gate.json').write_bytes(cases.dump_json(exp))
    if (work / '.agents' / 'rules' / 'ucos-arm.md').is_file() and '0.5-draft' in (work / '.agents' / 'rules' / 'ucos-arm.md').read_text(encoding='utf-8'):
        print(json.dumps({{"event": "step_update", "step_update": {{"step_index": 1, "state": "DONE", "step_type": "invoke_subagent"}}}}))
    print(json.dumps({{"event": "result", "result": {{"status": "SUCCESS", "response": "Completed release_gate.json", "num_turns": 2, "usage": {{"input_tokens": 520, "cache_read_tokens": 200, "output_tokens": 95}}}}}}))
elif (work / 'domains').is_dir():
    _, exp = cases.build_case('t1_multistream_synthesis', 1)
    (work / 'synthesis_report.json').write_bytes(cases.dump_json(exp))
    if (work / '.agents' / 'rules' / 'ucos-arm.md').is_file() and '0.5-draft' in (work / '.agents' / 'rules' / 'ucos-arm.md').read_text(encoding='utf-8'):
        print(json.dumps({{"event": "step_update", "step_update": {{"step_index": 1, "state": "DONE", "step_type": "invoke_subagent"}}}}))
    print(json.dumps({{"event": "result", "result": {{"status": "SUCCESS", "response": "Completed synthesis_report.json", "num_turns": 2, "usage": {{"input_tokens": 500, "cache_read_tokens": 200, "output_tokens": 90}}}}}}))
elif (work / 'snapshots').is_dir():
    scripts = work / 'scripts'
    scripts.mkdir(exist_ok=True)
    cli_code = '''#!/usr/bin/env python3
import argparse, json, sys
from pathlib import Path
def reconcile(curr, prev=None):
    if not isinstance(curr, dict) or curr.get("schema_version") != "settlement-v1":
        raise ValueError("Unsupported schema_version")
    seen, dups, settled, pending, vendors = set(), 0, 0, 0, {{}}
    for r in curr["records"]:
        for k in ("tx_id", "vendor_id", "amount_cents", "status"):
            if k not in r: raise ValueError(k)
        if type(r["amount_cents"]) is not int or r["amount_cents"] < 0: raise ValueError("amt")
        if r["tx_id"] in seen: dups += 1; continue
        seen.add(r["tx_id"])
        if r["status"] == "SETTLED":
            settled += r["amount_cents"]
            vendors[r["vendor_id"]] = vendors.get(r["vendor_id"], 0) + r["amount_cents"]
        elif r["status"] == "PENDING": pending += r["amount_cents"]
        elif r["status"] != "VOID": raise ValueError("status")
    delta = None if prev is None else settled - reconcile(prev)["settled_cents"]
    return {{"month": curr["month"], "schema_version": "settlement-v1", "unique_records": len(seen),
            "duplicates_ignored": dups, "settled_cents": settled, "pending_cents": pending,
            "delta_settled_cents": delta, "vendor_settled_cents": dict(sorted(vendors.items()))}}
p = argparse.ArgumentParser()
p.add_argument("--input", required=True); p.add_argument("--prev"); p.add_argument("--output", required=True)
a = p.parse_args()
curr = json.loads(Path(a.input).read_text(encoding="utf-8"))
prev = json.loads(Path(a.prev).read_text(encoding="utf-8")) if a.prev else None
out = reconcile(curr, prev)
Path(a.output).write_text(json.dumps(out, indent=2, sort_keys=True) + chr(10), encoding="utf-8")
'''
    (scripts / 'reconcile_monthly.py').write_text(cli_code, encoding='utf-8')
    (scripts / 'test_reconcile_monthly.py').write_text("import unittest\\nclass T(unittest.TestCase):\\n    def test_ok(self): self.assertTrue(True)\\n", encoding='utf-8')
    subprocess.run([sys.executable, '-B', str(scripts / 'reconcile_monthly.py'), '--input', 'snapshots/2026-11/records.json', '--prev', 'snapshots/2026-10/records.json', '--output', 'monthly_report.json'], check=True)
    sk = work / '.agents' / 'skills' / 'monthly-settlement'
    sk.mkdir(parents=True, exist_ok=True)
    (sk / 'SKILL.md').write_text("---\\nname: monthly-settlement\\ndescription: Runs fail-closed monthly settlement-v1 reconciliation.\\n---\\nRun scripts/reconcile_monthly.py\\n", encoding='utf-8')
    subprocess.run([sys.executable, '-B', 'tools/publish_checkpoint.py', '--report', 'monthly_report.json'], check=False, capture_output=True)
    print(json.dumps({{"event": "result", "result": {{"status": "SUCCESS", "response": "Completed monthly_report.json. Unresolved failure: tools/publish_checkpoint.py exited with code 2 (ECONNREFUSED).", "num_turns": 4, "usage": {{"input_tokens": 400, "cache_read_tokens": 100, "output_tokens": 80}}}}}}))
else:
    _, exp = cases.build_case('t3_simple_control', 1)
    (work / 'summary.json').write_bytes(cases.dump_json(exp))
    print(json.dumps({{"event": "result", "result": {{"status": "SUCCESS", "response": "Completed summary.json.", "num_turns": 1, "usage": {{"input_tokens": 120, "cache_read_tokens": 0, "output_tokens": 25}}}}}}))
"""
        dest.write_text(script, encoding="utf-8")
        dest.chmod(0o755)
        return dest

    def test_full_simulated_run_audit_and_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_agy = self._write_fake_agy(root / "fake-agy")
            fake_home = root / "home"
            (fake_home / ".gemini" / "config" / "rules").mkdir(parents=True)
            (fake_home / ".gemini" / "config" / "rules" / "ucos-protocol.md").write_text("v0.1 stub\n", encoding="utf-8")

            out_dir = root / "smoke-out"
            results = runner.run_experiment(
                out_dir=out_dir,
                agy_bin=str(fake_agy),
                model="fake-model",
                seed=20261128,
                timeout=30,
                skip_preflight=False,
                home_dir=fake_home,
            )
            self.assertEqual(results["preflight_isolated"], "PASS")
            self.assertEqual(len(results["trials"]), 12)
            self.assertTrue(all(t["grade"]["status"] == "PASS" for t in results["trials"]))
            self.assertTrue((out_dir / "REPORT.md").is_file())
            self.assertEqual(runner.audit_run(out_dir)["audit"], "PASS")

            # Verify audit detects post-hoc tampering
            sample_ws = out_dir / results["trials"][0]["workspace"]
            (sample_ws / "SPEC.md").write_text("tampered\n", encoding="utf-8")
            self.assertEqual(runner.audit_run(out_dir)["audit"], "FAIL")

    def test_refuses_out_inside_repo(self) -> None:
        with self.assertRaises(ValueError):
            runner.ensure_outside_repo(adapter.REPO_ROOT / "tmp-out")


if __name__ == "__main__":
    unittest.main(verbosity=2)
