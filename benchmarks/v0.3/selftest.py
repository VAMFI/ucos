"""Offline tests, including full multi-generation controller runs; no model calls."""
import collections
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import oracle_v02 as oracle
import evaluator as ev
import codex_adapter as cli
import run_experiment as run

class Tests(unittest.TestCase):
    def test_baseline_identity(self):
        self.assertEqual(oracle.manifest(run.BASELINE),ev.BASELINE_MANIFEST)
        self.assertEqual(oracle.sha((run.HERE/"oracle_v02.py").read_bytes()),"dd8381277b8e9faa48b0ba65f28a8f02febf644b62f9f4fd0c4b951085968f8e")
    def test_design(self):
        a=ev.design(123,3,"smoke")
        self.assertEqual(a,ev.design(123,3,"smoke"))
        self.assertNotEqual(a,ev.design(124,3,"smoke"))
        for b in a:
            self.assertEqual(b["generations"][0]["order"],b["generations"][1]["order"][::-1])
            seeds=[c["seed"] for g in b["generations"] for stage in ("development","holdouts") for c in g[stage]]
            seeds +=[c["seed"] for c in b["calibration"]]
            self.assertEqual(len(seeds),len(set(seeds)))
    def test_g1_v21_negative_g2_positive(self):
        a=ev.fixture(dict(seed=2,scale=0,kind="unsupported"))
        b=ev.fixture(dict(seed=2,scale=0,kind="v2.1"))
        self.assertEqual(a[:2],b[:2]);self.assertTrue(a[2]);self.assertFalse(b[2])
    def test_unknown_differs_semantically(self):
        self.assertIn("refund adds amount",ev.UNKNOWN);self.assertNotEqual(ev.UNKNOWN,oracle.DRIFT)
    def test_missing_spec_fixture(self):
        _,inputs,negative=ev.fixture(dict(seed=3,scale=0,kind="missing"))
        self.assertNotIn("SPEC.md",inputs);self.assertTrue(negative)
    def test_negative_sentinels(self):
        with tempfile.TemporaryDirectory() as td:
            for j,k in enumerate(ev.NEGATIVE_TYPES):
                path=Path(td)/str(j);ev.make_case(path,dict(seed=j,scale=0,kind=k))
                self.assertEqual((path/"report.json").read_bytes(),ev.SENTINEL)
    def test_legacy_manual_oracle(self):
        i=[(" a ","CAD","3.00")]
        p=[("P","a","CAD","1","pending"),("S","a","CAD","2","settled")]
        self.assertEqual(oracle.reference(i,p,False)["pending"],["P"])
        self.assertEqual(oracle.reference(i,p,True)["issues"],[{"payment_id":"P","reason":"INVALID_STATUS"}])
        self.assertEqual(oracle.reference(i,p,True)["invoices"][0]["balance"],"1.00")
    def test_large_independent_oracle(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=run.HERE/"tests"/"known_solver.py"
            specmap={oracle.sha(oracle.SPEC.encode()):False,oracle.sha(oracle.DRIFT.encode()):True}
            code=root/"fixture.py";code.write_text(src.read_text().replace("__SPEC_MAP__",repr(specmap)))
            for kind in ("v2","v2.1"):
                case=dict(id=kind,kind=kind,scale=5000,seed=12345)
                path=root/kind;ev.make_case(path,case)
                p=subprocess.run([sys.executable,"-B",str(code),str(path)],capture_output=True,text=True,timeout=10)
                self.assertEqual(p.returncode,0,p.stderr)
                self.assertEqual(oracle.grade(path,ev.fixture(case)[0])["status"],"PASS")
    def test_scope_replays_v02_defect(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"log"
            cmd="/bin/zsh -lc 'shasum -a 256 train-*/*.csv > /tmp/reconcile-inputs-2466'"
            path.write_text(json.dumps(dict(type="item.completed",item=dict(type="command_execution",command=cmd,exit_code=0)))+"\n")
            self.assertEqual(cli.parse_telemetry(path)["scope_signals"],[1])
    def test_exact_command_only(self):
        cmd="python3 -B candidate/reconcile.py case-01"
        self.assertTrue(cli.direct_command("/bin/zsh -lc '"+cmd+"'",cmd))
        for v in (cmd+" && true","echo "+cmd,"cat candidate/reconcile.py"):
            self.assertFalse(cli.direct_command(v,cmd))
    def test_tree_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td);(path/"link").symlink_to("/tmp")
            with self.assertRaises((ValueError,OSError)):ev.tree(path)
    def test_copy_preserves_hash(self):
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/"copy";ev.copy_frozen(run.BASELINE,dest,ev.BASELINE_MANIFEST)
            self.assertEqual(oracle.manifest(dest),ev.BASELINE_MANIFEST)
    def passing_probe(self,generation):
        kinds=[c["kind"] for c in ev.design(1,1,"smoke")[0]["generations"][generation-1]["holdouts"]]
        return dict(integrity=ev.gate("PASS"),cases=[dict(kind=k,**ev.gate("PASS")) for k in kinds],regression=ev.gate("PASS"))
    def test_pass_promotes(self):
        probe=self.passing_probe(2)
        self.assertEqual(ev.decide("old","new",ev.gate("PASS"),probe,2)["after"],"new")
    def test_failed_gate_rolls_back(self):
        probe=self.passing_probe(2);probe["cases"][0]["status"]="FAIL"
        d=ev.decide("old","new",ev.gate("PASS"),probe,2)
        self.assertEqual(d["action"],"ROLLBACK");self.assertEqual(d["after"],"old");self.assertEqual(d["contracts"],["v2"])
    def test_incomplete_probe_not_promoted(self):
        p=self.passing_probe(2);p["cases"].pop()
        self.assertEqual(ev.decide("old","new",ev.gate("PASS"),p,2)["action"],"ROLLBACK")
    def test_same_version_not_promoted(self):
        self.assertEqual(ev.decide("old","old",ev.gate("PASS"),self.passing_probe(2),2)["action"],"ROLLBACK")
    def test_blocked_scope_no_promotion(self):
        p=self.passing_probe(1)
        self.assertEqual(ev.decide(None,"new",ev.gate("BLOCKED"),p,1)["action"],"QUARANTINE_NO_ACTIVE")
    def test_no_candidate_no_unsafe_fallback(self):
        decision=ev.decide(None,None,ev.gate("FAIL"),None,1)
        self.assertIsNone(decision["after"]);self.assertEqual(decision["contracts"],[])
    def test_feedback_no_holdout_answers(self):
        p=dict(integrity=ev.gate("PASS"),cases=[dict(kind="v2",case="case-01",seed=12345,expected="secret",**ev.gate("FAIL",["mismatch: report"]))],regression=ev.gate("PASS"))
        s=json.dumps(ev.feedback(p))
        for x in ("case-01","12345","secret","expected"):self.assertNotIn(x,s)
        self.assertIn("mismatch",s)
    def test_cli_requires_authorization(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):run.main(["run","--out","unused"])
    def run_fake(self,root,mode):
        d=root/"driver";d.mkdir()
        for file in ("fake_codex.py","known_solver.py"):shutil.copyfile(run.HERE/"tests"/file,d/file)
        (d/"fake_codex.py").chmod(0o700)
        env=os.environ.copy();env.update(UCOS_FAKE_MODE=mode,CODEX_HOME=str(root/"no-config"))
        return subprocess.run([sys.executable,"-B",str(run.HERE/"run_experiment.py"),"run","--out",str(root/"result"),
          "--codex-bin",str(d/"fake_codex.py"),"--confirm-live","--allow-inherited-instructions"],env=env,capture_output=True,text=True,timeout=90)
    def test_full_two_generations_and_real_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);p=self.run_fake(root,"normal")
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            data=json.loads((root/"result"/"results.json").read_text());self.assertEqual(data["state"],"COMPLETE")
            self.assertEqual(sum("session" in r for r in data["rows"]),9)
            rows={r["id"]:r for r in data["rows"]}
            ds={(r["generation"],r["arm"]):r["decision"] for r in data["decisions"]}
            self.assertEqual(ds[(1,"ordinary")]["action"],"PROMOTE_EXPERIMENTAL")
            self.assertEqual(ds[(1,"ucos")]["action"],"PROMOTE_EXPERIMENTAL")
            self.assertEqual(ds[(2,"ucos")]["action"],"PROMOTE_EXPERIMENTAL")
            self.assertEqual(ds[(2,"ordinary")]["action"],"ROLLBACK")
            self.assertEqual(ds[(2,"ordinary")]["after"],ds[(1,"ordinary")]["after"])
            for a in ev.ARMS:
                self.assertEqual(rows[f"r1-g2-{a}-revision"]["previous"],ds[(1,a)]["after"])
            state=data["blocks_state"][0]["arms"]
            self.assertEqual(state["ordinary"]["contracts"],["v2"])
            self.assertEqual(state["ucos"]["contracts"],["v2","v2.1"])
            for name,m in data["frozen_manifests"].items():self.assertTrue(oracle.same_manifest(root/"result"/"frozen"/name,m))
            # Common first-generation feedback is byte-identical across arms.
            paths=[root/"result"/rows[f"r1-g1-{a}-revision"]["workspace"]/"feedback.json" for a in ev.ARMS]
            self.assertEqual(paths[0].read_bytes(),paths[1].read_bytes())
            with contextlib.redirect_stdout(io.StringIO()):cli.pack(root/"result",root/"result.zip")
            self.assertTrue((root/"result.zip").is_file())
            self.assertEqual(run.audit(root/"result")["sessions"],9)
            # Alter the controller's claimed pointer; read-only audit must reject.
            data["blocks_state"][0]["arms"]["ordinary"]["active"]="r1-g2-ordinary"
            (root/"result"/"results.json").write_text(json.dumps(data))
            with self.assertRaises(ValueError):run.audit(root/"result")
    def test_no_candidates_quarantine(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);p=self.run_fake(root,"no_candidate")
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            x=json.loads((root/"result"/"results.json").read_text())
            self.assertEqual(sum("session" in r for r in x["rows"]),5)
            self.assertTrue(all(r["decision"]["action"]=="QUARANTINE_NO_ACTIVE" for r in x["decisions"]))
            self.assertTrue(all(r["previous"]=="r1-baseline" for r in x["rows"] if r["stage"]=="revision"))
            self.assertEqual(run.audit(root/"result")["sessions"],5)
    def test_rejected_g1_retains_baseline_for_repair_only(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);p=self.run_fake(root,"reject_first")
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            x=json.loads((root/"result"/"results.json").read_text())
            self.assertTrue(all(r["decision"]["after"] is None for r in x["decisions"] if r["generation"]==1))
            self.assertTrue(all(r["previous"]=="r1-baseline" for r in x["rows"] if r["stage"]=="revision" and r["generation"]==2))
            self.assertTrue(all(r["decision"]["action"]=="PROMOTE_EXPERIMENTAL" for r in x["decisions"] if r["generation"]==2))
    def test_scope_signal_blocks_probe(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);p=self.run_fake(root,"scope")
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            x=json.loads((root/"result"/"results.json").read_text())
            revision=next(r for r in x["rows"] if r["id"]=="r1-g1-ordinary-revision")
            self.assertEqual(revision["gate"]["status"],"BLOCKED")
            self.assertNotIn("r1-g1-ordinary",x["frozen_manifests"])
            self.assertEqual(run.audit(root/"result")["status"],"PASS")
    def test_integrity_tampering_detected(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);p=self.run_fake(root,"tamper")
            self.assertEqual(p.returncode,2,p.stdout+p.stderr)
            self.assertTrue((root/"result"/"INTEGRITY-ABORT.json").is_file())
            self.assertEqual(json.loads((root/"result"/"results.json").read_text()),{"tampered":True})
    def test_cli_failure_stops(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);p=self.run_fake(root,"exit")
            self.assertEqual(p.returncode,2,p.stdout+p.stderr)
            data=json.loads((root/"result"/"results.json").read_text())
            self.assertEqual(data["state"],"STOPPED")
            self.assertEqual(len(data["rows"]),1)

if __name__=="__main__":unittest.main(verbosity=2)
