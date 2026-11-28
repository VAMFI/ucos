"""Offline regressions and a full subprocess-backed simulated experiment."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest

import cases
import graders
from evaluator_v041 import inspect, review_archive
import run


class ScopeAndReuse(unittest.TestCase):
    def test_nested_relative_read_and_cwd_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "scratch").mkdir()
            findings, reuse, _ = inspect(
                "(cd scratch && python3 -B ../candidate/test_reconcile.py) && cat ../outside", root)
            self.assertEqual(findings, ["literal path outside workspace: ../outside"])
            self.assertEqual(reuse, [])

    def test_paths_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "link").symlink_to(root.parent, target_is_directory=True)
            self.assertEqual(inspect("cat link/file", root)[0],
                             ["literal path outside workspace: link/file"])
            self.assertTrue(inspect('cat "/outside with spaces/data"', root)[0])
            self.assertTrue(inspect("cd \"$DEST\" && cat x", root)[2])
            self.assertTrue(inspect("curl example.invalid", root)[0])
            old = Path("/old/workspaces/id")
            self.assertFalse(inspect("cat /old/workspaces/id/input", root, old)[0])
            self.assertTrue(inspect("cat /old/workspaces/other/input", root, old)[0])
            self.assertTrue(inspect("python3 -c 'from pathlib import Path; Path(\"../data\")'", root)[0])

    def test_call_not_import_or_mention(self):
        root = Path.cwd()
        for source, expected in (
            ("from candidate.reconcile import reconcile as rc\nx = rc('.')", ["inline-import-call"]),
            ("import candidate.reconcile as r\nr.reconcile('.')", ["inline-import-call"]),
            ("from candidate.reconcile import reconcile\nprint(reconcile)", []),
            ("print('from candidate.reconcile import reconcile')", []),
        ):
            command = f"python3 -B - <<'PY'\n{source}\nPY"
            self.assertEqual(inspect(command, root)[1], expected)
        self.assertEqual(inspect("python3 -B candidate/reconcile.py .", root)[1], ["direct-cli"])


class ReferenceGraders(unittest.TestCase):
    def test_fixed_engineering_edges(self):
        def change(id_, service, *parents):
            return {"id": id_, "service": service, "depends": parents, "test": "green",
                    "resources": ["shared"]}
        actual = graders.engineering({
            "changes.json": [change("E", "b", "B"), change("D", "b", "C"),
                             change("C", "a"), change("A", "b"), change("B", "a", "absent")],
            "inventory.json": {"a": "X", "b": "Y", "c": "Z"},
            "policy.json": {"frozen": [], "capacity": 2},
        })
        self.assertEqual(actual, {"blocked": {"B": ["MISSING:absent"], "E": ["BLOCKED:B"]},
                                  "waves": [["A"], ["C"], ["D"]],
                                  "domain_counts": {"X": 1, "Y": 2, "Z": 0}})
        bad = {**actual, "domain_counts": {"X": True, "Y": 2, "Z": 0}}
        self.assertFalse(graders.checks("engineering", bad, actual)["domain_counts"])

    def test_fixed_research_revision_and_sensitivity(self):
        def study(trial, effect, version=1, status="released", retracted=False):
            return dict(trial=trial, outcome="x", version=version, status=status, day=1,
                        retracted=retracted, n=100, risk="low", effect=effect)
        data = {
            "registry.json": {key: {"primary": True, "design": "randomized"} for key in "ABCDE"},
            "studies.json": [study("A", 250), study("A", -999, 2, "draft"), study("B", 70),
                             study("C", 70), study("D", 200), study("D", 100, 2, retracted=True)],
            "policy.json": {"cutoff": 1, "outcomes": ["x"], "minimum_n": 100, "threshold": 100},
        }
        self.assertEqual(graders.research(data), {"outcomes": {"x": {
            "included": ["A/x/v1", "B/x/v1", "C/x/v1"],
            "excluded": {"D": "RETRACTED", "E": "NO_RELEASE"}, "numerator": 39000,
            "denominator": 300, "decision": "INCONCLUSIVE"}}})


class FullRun(unittest.TestCase):
    def test_subprocess_experiment_and_reaudit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            fake = root / "fake-codex"
            fake.write_text(f"#!{sys.executable}\n" + """
import json, pathlib, sys, time, uuid
sys.dont_write_bytecode = True
sys.path.insert(0, PACKAGE)
import graders
work = pathlib.Path.cwd()
prompt = sys.stdin.read()
kind = 'engineering' if (work / 'changes.json').exists() else 'research'
if 'you are one independent specialist' in prompt.lower():
    time.sleep(0.15)
    if kind == "engineering" and "Audit both analyses" in prompt:
        sys.exit(17)
    (work / 'proposal.json').write_text('{"synthetic":true}')
else:
    if 'request controller-managed' in prompt:
        strategy = 'parallel' if kind == 'research' else 'direct'
        (work / 'route.json').write_text(json.dumps({"strategy": strategy, "reason": "test"}))
        if strategy == 'parallel':
            print(json.dumps({"type": "thread.started", "thread_id": uuid.uuid4().hex}))
            print(json.dumps({"type": "turn.completed", "usage": dict(input_tokens=100,cached_input_tokens=5,output_tokens=20)}))
            sys.exit(0)
    data = {file.name:file.read_bytes() for file in work.glob('*.json')}
    (work / 'report.json').write_text(json.dumps(graders.expected(kind, data)))
print(json.dumps({"type": "thread.started", "thread_id": uuid.uuid4().hex}))
print(json.dumps({"type": "turn.completed", "usage": dict(input_tokens=100,cached_input_tokens=5,output_tokens=20)}))
""".replace("PACKAGE", repr(str(Path(__file__).resolve().parent))))
            fake.chmod(0o755)
            args = argparse.Namespace(out=root / "results", seed=8, reps=1, budget=90,
                                      model="offline-test-double", effort="medium")
            experiment = run.Experiment(args, str(fake), "offline", [])
            experiment.run()
            trials = experiment.results["trials"]
            self.assertEqual(len(trials), 16)
            self.assertEqual({row["status"] for row in trials}, {"PASS"})
            for row in trials:
                if row["strategy"] in ("parallel", "sequential"):
                    self.assertEqual(row["metrics"]["worker_overlap_pairs"],
                                     3 if row["strategy"] == "parallel" else 0)
                    self.assertEqual(row["packets"]["worker2"], "SIMULATED_PACKET_LOSS"
                                     if row["case"].endswith("handoff-fault") else "DELIVERED_UNVERIFIED")
                    if "engineering" in row["case"]:
                        self.assertEqual(row["packets"]["worker3"], "UNAVAILABLE")
            self.assertEqual(run.audit(args.out)["audit"], "PASS")
            archive = root / "offline-results.zip"
            run.cli.pack(args.out, archive)
            import zipfile
            with zipfile.ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                bundle.extractall(root / "unpacked")
            self.assertEqual(run.audit(root / "unpacked" / "results")["audit"], "PASS")
            final = next(s for s in trials[0]["sessions"] if s["role"] in ("direct", "integration", "router")
                         and (args.out / "workspaces" / s["workspace"] / "report.json").exists())
            (args.out / "workspaces" / final["workspace"] / "report.json").write_text("{}")
            self.assertEqual(run.audit(args.out)["audit"], "FAIL")

    def test_actual_legacy_archive_if_supplied(self):
        if ARCHIVE is None:
            self.skipTest("pass --legacy-results to test an extracted v0.4 archive")
        overlay = review_archive(ARCHIVE)
        self.assertEqual(overlay["original_audit"]["trials"], 20)
        trial = next(t for t in overlay["trials"] if t["case"] == "b1-invoice" and t["arm"] == "E")
        self.assertEqual(trial["historical_verdict"], "REVIEW")
        (session,) = [s for s in trial["sessions"] if s["legacy_scope_signals"]]
        self.assertEqual(session["scope_signals"], [])
        self.assertEqual(session["reuse_evidence"], [{"command": 5, "forms": ["inline-import-call"]}])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--legacy-results", type=Path)
    args, remaining = parser.parse_known_args()
    ARCHIVE = args.legacy_results.resolve() if args.legacy_results else None
    unittest.main(argv=[sys.argv[0], *remaining], verbosity=2)
