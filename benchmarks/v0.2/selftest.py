#!/usr/bin/env python3
"""Offline tests of benchmark and runner. No credentials, network, or model calls."""
import collections
import contextlib
import io
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import benchmark as b
import run_experiment as r
sys.path.insert(0,str(Path(__file__).resolve().parent/"tests"))
from known_solver import solve

class BenchmarkTests(unittest.TestCase):
    def test_valid_amounts(self):
        for raw,n in [("1e-2",1),("+.50",50),("000.0100",1),("1.",100),
                      ("1E+100",10**102),(" 10.000 ",1000),("9"*70,int("9"*70)*100)]:
            self.assertEqual(b.cents(raw),n,raw)
    def test_invalid_amounts(self):
        for raw in ["","NaN","Infinity","-Infinity","0","-0","-0.01","0.001","1_0","1,00",
                    "١٢", "1e101","1e0001","9"*81,"1e-100",".","+", "--1","1.0.0"]:
            self.assertIsNone(b.cents(raw),raw)
    def test_money(self):
        self.assertEqual([b.money(n) for n in (0,1,-1,105,-105,10**40+3)],
                         ["0.00","0.01","-0.01","1.05","-1.05",str(10**38)+".03"])
    def test_manual_oracle(self):
        i=[(" A ","cad","1"),("B","USD","2"),("C","CAD","3")]
        p=[("X","a","cad","0.5","settled"),(" x "," A ","CAD",".50"," SETTLED "),
           ("Y","a","CAD","2","refund"),("P","missing","CAD","1","pending"),
           ("Q","B","USD","0.001","pending"),("R","B","USD","1","settled"),
           ("r","b","USD","1.00","SETTLED"),("R","B","USD","2","settled"),
           ("S","C","USD","1","settled"),("T","missing","CAD","1","settled")]
        expected={"invoices":[dict(invoice_id="A",currency="CAD",total="1.00",net_paid="-1.50",balance="2.50",state="unpaid"),
                               dict(invoice_id="B",currency="USD",total="2.00",net_paid="0.00",balance="2.00",state="unpaid"),
                               dict(invoice_id="C",currency="CAD",total="3.00",net_paid="0.00",balance="3.00",state="unpaid")],
                  "issues":[dict(payment_id=p,reason=q) for p,q in [("Q","INVALID_AMOUNT"),("R","CONFLICTING_PAYMENT_ID"),
                          ("S","CURRENCY_MISMATCH"),("T","UNKNOWN_INVOICE")]],
                  "pending":["P"],"duplicates_ignored":2}
        self.assertEqual(b.reference(i,p),expected)
        expected["pending"]=[];expected["issues"].insert(0,dict(payment_id="P",reason="INVALID_STATUS"))
        self.assertEqual(b.reference(i,p,True),expected)
    def test_permutation(self):
        i,p,d=b.fixture(123,1000)
        self.assertEqual(b.reference(i,p,d),b.reference(i[::-1],p[::-1],d))
    def test_drift_changes_only_pending(self):
        i,p,_=b.fixture(123,100)
        a,z=b.reference(i,p),b.reference(i,p,True)
        self.assertTrue(a["pending"]);self.assertEqual(z["pending"],[])
        for k in ("invoices","duplicates_ignored"):self.assertEqual(a[k],z[k])
        self.assertEqual({x["payment_id"] for x in z["issues"]}-{x["payment_id"] for x in a["issues"]},set(a["pending"]))
    def test_holdout_has_unseen_combinations(self):
        train=b.fixture(1,0)
        hold=b.fixture(1,0,challenge=True)
        self.assertGreater(len(hold[0]),len(train[0]))
        self.assertIn("1e100",[x[2] for x in hold[0]])
        self.assertNotIn("1e100",[x[2] for x in train[0]])
        self.assertEqual(b.reference(*hold)["duplicates_ignored"],4)
    def test_seed_reproducible(self):
        self.assertEqual(b.fixture(4,100),b.fixture(4,100))
        self.assertNotEqual(b.fixture(4,100),b.fixture(5,100))
    def test_control_balance(self):
        blocks=b.design("standard",123,3)
        for block in blocks:
            orders=[c["order"] for c in block["cases"]]
            for pos in range(4):self.assertEqual({o[pos] for o in orders},set(b.ARMS))
            self.assertEqual(len({(a,z) for o in orders for a,z in zip(o,o[1:])}),12)
            self.assertEqual(sum(c["drift"] for c in block["cases"]),1)
            self.assertEqual(set(block["train_order"]),{"N0","N1","T0","T1"})
    def test_independent_solver_many_cases(self):
        with tempfile.TemporaryDirectory() as t:
            for n,scale in enumerate([0,0,100,1000,5000,10000]):
                for drift in (False,True):
                    path=Path(t)/f"{n}-{drift}";batch=b.fixture(18+n,scale,drift,challenge=True)
                    b.prepare(path,batch);solve(path,drift)
                    self.assertEqual(b.grade(path,batch)["status"],"PASS")
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"batch";self.batch=b.fixture(4,0)
        b.prepare(self.path,self.batch);solve(self.path)
    def test_exact_grade_pass(self):self.assertEqual(b.grade(self.path,self.batch)["status"],"PASS")
    def test_modified_csv_fails(self):
        (self.path/"payments.csv").write_text("tampered")
        self.assertEqual(b.grade(self.path,self.batch)["status"],"FAIL")
    def test_modified_spec_fails(self):
        (self.path/"SPEC.md").write_text(b.DRIFT)
        self.assertEqual(b.grade(self.path,self.batch)["status"],"FAIL")
    def test_missing_report_blocked(self):
        (self.path/"report.json").unlink();self.assertEqual(b.grade(self.path,self.batch)["status"],"BLOCKED")
    def test_count_float_fails(self):
        p=self.path/"report.json";x=json.loads(p.read_text());x["duplicates_ignored"]=float(x["duplicates_ignored"])
        p.write_text(json.dumps(x));self.assertEqual(b.grade(self.path,self.batch)["status"],"FAIL")
    def test_extra_key_fails(self):
        p=self.path/"report.json";x=json.loads(p.read_text());x["extra"]=1
        p.write_text(json.dumps(x));self.assertEqual(b.grade(self.path,self.batch)["status"],"FAIL")
    def test_invalid_json_rejected(self):
        for x in ['{"a":1,"a":2}', '{"x":NaN}', '{"x":Infinity}']:
            with self.assertRaises(ValueError):b.strict_json(x)
    def test_symlink_report_rejected(self):
        p=self.path/"report.json";raw=p.read_bytes();p.unlink();t=Path(self.tmp.name)/"outside";t.write_bytes(raw)
        p.symlink_to(t);self.assertEqual(b.grade(self.path,self.batch)["status"],"BLOCKED")
    def test_manifest_and_tamper(self):
        p=self.path/"candidate";p.mkdir()
        (p/"README.md").write_text("usage");(p/"reconcile.py").write_text("pass")
        m=b.manifest(p);self.assertTrue(b.same_manifest(p,m))
        (p/"reconcile.py").write_text("changed");self.assertFalse(b.same_manifest(p,m))
    def test_manifest_symlink_rejected(self):
        p=self.path/"candidate";p.mkdir();(p/"README.md").symlink_to(self.path/"SPEC.md")
        (p/"reconcile.py").write_text("pass")
        with self.assertRaises(ValueError):b.manifest(p)
    def test_manifest_extra_directory_rejected(self):
        p=self.path/"candidate";p.mkdir();(p/"README.md").write_text("usage");(p/"reconcile.py").write_text("pass")
        (p/"__pycache__").mkdir()
        with self.assertRaises(ValueError):b.manifest(p)

class RunnerTests(unittest.TestCase):
    def test_direct_command_parser(self):
        for cmd in [r.REUSE_COMMAND,"/bin/zsh -lc 'python3 -B candidate/reconcile.py .'",
                    '/bin/bash -c "python3 -B candidate/reconcile.py ."']:
            self.assertTrue(r.direct_command(cmd,r.REUSE_COMMAND),cmd)
        for cmd in ["cat candidate/reconcile.py","echo python3 -B candidate/reconcile.py .",
                    r.REUSE_COMMAND+" && true",r.REUSE_COMMAND+"; true","python3 candidate/reconcile.py ."]:
            self.assertFalse(r.direct_command(cmd,r.REUSE_COMMAND),cmd)
    def test_telemetry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x"
            p.write_text('\n'.join(json.dumps(x) for x in [
                {"type":"thread.started","thread_id":"abc"},
                {"type":"item.completed","item":{"type":"command_execution","command":r.REUSE_COMMAND,"exit_code":0,"status":"completed"}},
                {"type":"turn.completed","usage":{"input_tokens":99,"cached_input_tokens":40,"output_tokens":12}}]))
            t=r.parse_telemetry(p);self.assertEqual(t["uncached_input_tokens"],59);self.assertEqual(t["known_tool_calls"],1)
            self.assertEqual(r.observed_reuse(t)["direct_successes"],1)
            p.write_text(p.read_text()+"\nINVALID")
            self.assertIsNone(r.parse_telemetry(p)["usage"])
    def test_invalid_cached_count_is_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x";p.write_text('{"type":"turn.completed","usage":{"input_tokens":1,"cached_input_tokens":2,"output_tokens":3}}')
            self.assertIsNone(r.parse_telemetry(p)["usage"])
    def test_missing_usage_not_zero(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x";p.write_text('{"type":"turn.completed","usage":{"output_tokens":0}}')
            self.assertIsNone(r.parse_telemetry(p)["usage"])
    def test_pack_roundtrip(self):
        import zipfile
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"results";root.mkdir()
            (root/"results.json").write_text("{}")
            (root/"logs").mkdir();(root/"logs"/"x.txt").write_text("evidence")
            output=Path(d)/"test.zip"
            with contextlib.redirect_stdout(io.StringIO()):r.pack(root,output)
            with zipfile.ZipFile(output) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(z.read("results/logs/x.txt"),b"evidence")
            with self.assertRaises(ValueError):r.pack(root,output)
    def test_pack_refuses_links(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"results";root.mkdir()
            (root/"results.json").write_text("{}")
            (root/"link").symlink_to(Path(d))
            out=Path(d)/"forbidden.zip"
            with self.assertRaises(ValueError):r.pack(root,out)
            self.assertFalse(out.exists())
    def test_run_requires_authorization(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as e:r.main(["run","--out","unused"])
            self.assertEqual(e.exception.code,2)
    def test_profile_sizes(self):
        self.assertEqual(r.estimate(b.design("smoke",1,1)),28)
        self.assertEqual(r.estimate(b.design("standard",1,3)),84)
    def run_fake(self,root,env_overrides=None):
        env=os.environ.copy();env.update(env_overrides or {})
        env["CODEX_HOME"]=str(root/"empty-codex-home")
        driver=root/"test-driver";driver.mkdir()
        for name in ("fake_codex.py","known_solver.py"):
            shutil.copyfile(r.HERE/"tests"/name,driver/name)
        (driver/"fake_codex.py").chmod(0o700)
        return subprocess.run([sys.executable,str(r.HERE/"run_experiment.py"),"run","--profile","smoke",
             "--codex-bin",str(driver/"fake_codex.py"),"--out",str(root/"result"),"--confirm-live",
             "--allow-inherited-instructions"],capture_output=True,text=True,env=env,timeout=90)
    def test_full_offline_integration(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=self.run_fake(root)
            self.assertEqual(p.returncode,0,p.stderr+"\n"+p.stdout)
            x=json.loads((root/"result"/"results.json").read_text())
            self.assertEqual(x["state"],"COMPLETE");self.assertEqual(len(x["rows"]),28)
            rows=x["rows"];self.assertEqual(sum("session" in row for row in rows),27)
            self.assertEqual(len({row["session"]["telemetry"]["thread_ids"][0] for row in rows if "session" in row}),27)
            self.assertTrue(all(row["status"]=="PASS" for row in rows if row["stage"]=="transfer"))
            t1=[row for row in rows if row["stage"]=="probe" and row["arm"]=="T1"]
            self.assertEqual(collections.Counter(row["status"] for row in t1),{"PASS":4})
            t0={row["kind"]:row["status"] for row in rows if row["stage"]=="probe" and row["arm"]=="T0"}
            self.assertEqual(t0,{"compatible":"PASS","drift":"FAIL","regression":"BLOCKED"})
            compatible=[row for row in rows if row["stage"]=="transfer" and not row["drift"] and row["arm"] in "CD"]
            self.assertTrue(all(row["reuse"]["direct_successes"]==1 and row["candidate_unchanged"] for row in compatible))
            drift_d=next(row for row in rows if row["stage"]=="transfer" and row["drift"] and row["arm"]=="D")
            self.assertEqual(drift_d["drift_evidence"],"direct rejection observed")
            report=(root/"result"/"REPORT.md").read_text()
            self.assertIn("T1: artifact hard gates PASS on tested cases",report)
            self.assertIn("T0: artifact hard gates not passed",report)
            self.assertIn("no automatic promotion",report)
            with contextlib.redirect_stdout(io.StringIO()):
                r.pack(root/"result",root/"result.zip")
            self.assertTrue((root/"result.zip").is_file())
    def test_missing_candidate_blocks_without_substitution(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=self.run_fake(root,{"UCOS_FAKE_NO_CANDIDATE":"1"})
            self.assertEqual(p.returncode,0,p.stderr+"\n"+p.stdout)
            x=json.loads((root/"result"/"results.json").read_text())
            blocked=[row for row in x["rows"] if row["status"]=="BLOCKED"]
            self.assertEqual(len(blocked),16)
            self.assertTrue(all("session" not in row for row in blocked))
            self.assertEqual(x["state"],"COMPLETE")
    def test_failed_cli_stops_and_preserves_logs(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=self.run_fake(root,{"UCOS_FAKE_FAIL":"1"})
            self.assertEqual(p.returncode,2,p.stderr+"\n"+p.stdout)
            x=json.loads((root/"result"/"results.json").read_text())
            self.assertEqual(x["state"],"STOPPED");self.assertEqual(len(x["rows"]),1)
            self.assertEqual(x["rows"][0]["session"]["exit_code"],7)

if __name__=="__main__":unittest.main(verbosity=2)
