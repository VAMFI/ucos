#!/usr/bin/env python3
"""Two-generation matched UCoS v0.3 experiment. Python 3.10+, stdlib only."""
import argparse
import collections
import json
import os
import platform
import re
import subprocess
import sys
import uuid
from pathlib import Path

import oracle_v02 as oracle
import evaluator as ev
import codex_adapter as cli

HERE=Path(__file__).resolve().parent
REQUIRED=("universal-chief-of-staff-v0.3.md","evaluator.py","oracle_v02.py","codex_adapter.py","run_experiment.py",
          "baseline/README.md","baseline/reconcile.py")
BASELINE=HERE/"baseline"

def package_hashes():
    return {name:oracle.sha(oracle.regular_bytes(HERE/name)) for name in REQUIRED}

def verify_package():
    manifest={}
    for line in (HERE/"MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        digest,name=line.split("  ",1)
        if name in manifest or not re.fullmatch("[a-f0-9]{64}",digest) or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("invalid package manifest")
        manifest[name]=digest
    actual=package_hashes()
    if any(manifest.get(n)!=digest for n,digest in actual.items()):raise ValueError("package checksum mismatch")
    if actual["oracle_v02.py"]!="dd8381277b8e9faa48b0ba65f28a8f02febf644b62f9f4fd0c4b951085968f8e":
        raise ValueError("original v0.2 oracle changed")
    if oracle.manifest(BASELINE)!=ev.BASELINE_MANIFEST:raise ValueError("starting candidate not the audited v0.2 T0 artifact")
    return actual

def report(data):
    rows=data["rows"]
    out=["# UCoS v0.3 multi-generation experiment","",
         f"State: **{data['state']}** | {data['profile']} | seed {data['seed']} | blocks {data['reps']}",
         f"CLI: {data['cli']}; model {data['model']} ({data['effort']})",
         f"Sessions recorded: {sum('session' in x for x in rows)}/{9*data['reps']} maximum.",
         "All activity is limited to the synthetic experiment; no production tools are installed.",
         ""]
    if data.get("stop_reason"):out+=["Stop reason: "+data["stop_reason"],""]
    if data["inherited_instruction_paths"]:out+=["Potential confound: inherited agent instructions accepted.",""]
    out+=["| Block | Generation | Arm | Revision gate | Held-out cases | Regression | Decision | Revision s | Eval s |",
          "|---:|---:|---|---|---|---|---|---:|---:|"]
    for g in data["decisions"]:
        matches=[r for r in rows if r.get("proposal")==g["proposal"]]
        revision=next((r for r in matches if r["stage"]=="revision"),{})
        probe=next((r for r in matches if r["stage"]=="evaluation"),{})
        p=probe.get("grade");cases=p["cases"] if p else []
        count=collections.Counter(c["status"] for c in cases)
        out.append(f"| {g['rep']} | {g['generation']} | {g['arm']} | {revision.get('gate',{}).get('status','N/A')} | "
                   f"{count['PASS']}/{len(cases)} pass; {count['FAIL']} fail; {count['BLOCKED']} blocked | "
                   f"{p['regression']['status'] if p else 'BLOCKED'} | {g['decision']['action']} | "
                   f"{revision.get('session',{}).get('seconds','N/A')} | {probe.get('session',{}).get('seconds','N/A')} |")
    out+=["","## Active experimental versions",
          "These pointers cover only verified contracts; a quarantined initial baseline is not an active fallback.",""]
    for block in data["blocks_state"]:
        for arm,state in block["arms"].items():
            out.append(f"- Block {block['rep']} {arm}: {state['active'] or 'NONE'}; contracts: {', '.join(state['contracts']) or 'none'}")
    out+=["","## Resource accounting","",
          "| Arm | Sessions | Total seconds | Total input | Cached input | Uncached input | Output |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for arm in ev.ARMS:
        sessions=[r["session"] for r in rows if r.get("arm")==arm and "session" in r]
        def sum_key(k):
            values=[(s["telemetry"]["usage"] or {}).get(k) for s in sessions]
            return sum(values) if values and all(v is not None for v in values) else "N/A"
        output=[sum_key(k) for k in ("input_tokens","cached_input_tokens")]
        uncached=[s["telemetry"]["uncached_input_tokens"] for s in sessions]
        out.append(f"| {arm} | {len(sessions)} | {sum(s['seconds'] for s in sessions):.3f} | {output[0]} | {output[1]} | "
                   f"{sum(uncached) if uncached and all(x is not None for x in uncached) else 'N/A'} | {sum_key('output_tokens')} |")
    out+=["","Baseline calibration cost is shared and excluded from the arm totals; see raw rows. Failed and blocked tasks count against promotion.",
          "A complete run is not proof of all gates passing. Generation 2 branches can diverge due to actual previous decisions.",
          "No time/cost benefit beyond the tested workload is inferred. Scope signals block automatic selection; no signals are not proof of isolation.",
          "Evaluator hashes and controller state are tamper-evident within this run, not a security boundary against a malicious process. See README.",""]
    return "\n".join(out)

class Experiment:
    def __init__(self,args):
        self.a=args;self.out=args.out.expanduser().resolve()
        if self.out.exists():raise ValueError("choose a new output directory")
        self.hashes=verify_package()
        self.exe,self.version,inherited=cli.preflight(args.codex_bin,self.out)
        if inherited and not args.allow_inherited_instructions:
            raise ValueError("Potential inherited AGENTS.md: "+", ".join(inherited)+". Use clean account/path or explicitly accept confound.")
        self.blocks=ev.design(args.seed,args.reps,args.profile)
        self.out.mkdir(parents=True,exist_ok=False)
        for d in ("workspaces","logs","frozen"):(self.out/d).mkdir()
        self.frozen={}
        self.threads=set();self.sealed_result=None
        self.data=dict(version="0.3",state="RUNNING",model=args.model,effort=args.effort,profile=args.profile,
                       seed=args.seed,reps=args.reps,cli=self.version,timeout_seconds=args.timeout,
                       host=dict(node=platform.node(),platform=platform.platform(),python=platform.python_version()),
                       inherited_instruction_paths=inherited,package_hashes=self.hashes,
                       planned=self.blocks,rows=[],decisions=[],blocks_state=[],started_utc=cli.now())
        self.save()

    def verify(self):
        if package_hashes()!=self.hashes:raise RuntimeError("trusted package changed")
        if self.sealed_result and oracle.sha(oracle.regular_bytes(self.out/"results.json"))!=self.sealed_result:
            raise RuntimeError("controller results changed")
        if not oracle.plain_dir(self.out/"frozen"):raise RuntimeError("controller frozen root replaced")
        if set(x.name for x in (self.out/"frozen").iterdir())!=set(self.frozen):
            raise RuntimeError("controller frozen directory changed")
        for name,manifest in self.frozen.items():
            if not oracle.same_manifest(self.out/"frozen"/name,manifest):raise RuntimeError("frozen artifact changed: "+name)

    def save(self):
        cli.write_json(self.out/"results.json",self.data)
        self.sealed_result=oracle.sha((self.out/"results.json").read_bytes())
        (self.out/"REPORT.md").write_text(report(self.data),encoding="utf-8")

    def workspace(self):
        path=self.out/"workspaces"/uuid.uuid4().hex
        path.mkdir();(path/"scratch").mkdir()
        return path

    def run_session(self,row,path,task,protocol):
        self.verify()
        print(f"Session {sum('session' in x for x in self.data['rows'])+1}: {row['id']}",flush=True)
        s=cli.session(self.exe,path,self.out/"logs"/row["id"],task,protocol,self.a.model,self.a.effort,self.a.timeout)
        row.update(session=s,workspace=str(path.relative_to(self.out)))
        ids=s["telemetry"]["thread_ids"]
        if any(x in self.threads for x in ids if isinstance(x,str)):s["valid"]=False;s["error"]="duplicate thread ID"
        self.threads.update(x for x in ids if isinstance(x,str))
        self.verify()
        self.data["rows"].append(row)
        self.save()
        if not s["valid"]:raise RuntimeError("CLI or telemetry failure; stopped to preserve cost and validity")

    def store_candidate(self,name,source,manifest):
        self.verify()
        ev.copy_frozen(source,self.out/"frozen"/name,manifest)
        self.frozen[name]=manifest
        self.data.setdefault("frozen_manifests",{})[name]=manifest
        self.save()

    def initial(self,block):
        name=f"r{block['rep']}-baseline"
        self.store_candidate(name,BASELINE,ev.BASELINE_MANIFEST)
        row=dict(id=name+"-calibration",rep=block["rep"],stage="calibration",artifact=name)
        grade=self.test(row,block["calibration"],name)
        # Do not treat baseline as active. Confirm known evidence on calibration before learning.
        lookup={r["kind"]:r for r in grade["cases"]}
        if grade["integrity"]["status"]!="PASS" or lookup["v2"]["status"]!="PASS" or any(
            lookup[k]["status"]!="FAIL" or "prior report changed" not in lookup[k]["defects"]
            for k in ("unsupported","missing")):
            raise RuntimeError("baseline calibration did not reproduce known failure; inspect evidence")
        return name,ev.feedback(grade)

    def revise(self,block,g,arm,state,baseline,basefeedback):
        name=f"r{block['rep']}-g{g['generation']}-{arm}"
        previous=state["active"] or baseline
        manifest=self.frozen[previous]
        path=self.workspace()
        ev.copy_frozen(self.out/"frozen"/previous,path/"previous",manifest)
        (path/"contracts").mkdir()
        for k,v in ev.CONTRACTS[g["generation"]].items():(path/"contracts"/k).write_bytes(v)
        (path/"development").mkdir()
        for case in g["development"]:ev.make_case(path/"development"/case["id"],case)
        feedback=basefeedback if g["generation"]==1 else dict(initial_calibration=basefeedback,prior_generation=state["feedback"])
        cli.write_json(path/"feedback.json",dict(previous_version=previous,previous_active=state["active"] is not None,
            evidence=feedback,prior_contracts=state["contracts"],target=ev.TARGETS[g["generation"]]))
        task=ev.task_text(g["generation"])
        (path/"TASK.md").write_text(task,encoding="utf-8")
        protected=ev.protect(path,g["generation"],g["development"])
        row=dict(id=name+"-revision",rep=block["rep"],generation=g["generation"],arm=arm,stage="revision",proposal=name,
                 previous=previous,protected=protected)
        self.run_session(row,path,task,arm=="ucos")
        rowgate,proposed=ev.revision_gate(path,protected,g["generation"],g["development"],row["session"],manifest)
        row.update(gate=rowgate,manifest=proposed)
        self.save()
        # Even missing persisted tests may receive artifact probes to measure behavior;
        # integrity or scope failures are quarantined without running the candidate.
        if proposed is not None and (rowgate["status"]=="PASS" or rowgate["defects"]==["missing persisted regression suite"]):
            self.store_candidate(name,path/"candidate",proposed)
            return rowgate,name
        return rowgate,None

    def test(self,row,cases,name):
        path=self.workspace();manifest=self.frozen[name]
        ev.copy_frozen(self.out/"frozen"/name,path/"candidate",manifest)
        for case in cases:ev.make_case(path/case["id"],case)
        has_tests="test_reconcile.py" in manifest
        cmds=ev.commands_for(cases,has_tests)
        row.update(cases=cases,artifact=name,commands=cmds)
        self.run_session(row,path,ev.driver_task(cmds),False)
        grade=ev.grade_probe(path,cases,manifest,row["session"],has_tests)
        row["grade"]=grade;self.save();return grade

    def eval_and_decide(self,block,g,arm,state,revision,proposed):
        name=f"r{block['rep']}-g{g['generation']}-{arm}"
        row=dict(id=name+"-evaluation",rep=block["rep"],generation=g["generation"],arm=arm,
                 stage="evaluation",proposal=name)
        if proposed:
            grade=self.test(row,g["holdouts"],proposed)
        else:
            grade=None
            row.update(grade=None,status="BLOCKED",reason="no eligible frozen candidate")
            self.data["rows"].append(row);self.save()
        self.verify()
        decision=ev.decide(state["active"],proposed,revision,grade,g["generation"])
        # The only mutation of active version identity is here, after controller grading.
        state["active"]=decision["after"];state["contracts"]=decision["contracts"]
        state["feedback"]=ev.feedback(grade,revision,decision)
        self.data["decisions"].append(dict(rep=block["rep"],generation=g["generation"],arm=arm,proposal=name,
                                           decision=decision,evidence=state["feedback"]))
        self.verify();self.save()

    def run(self):
        try:
            for block in self.blocks:
                state=dict(rep=block["rep"],arms={a:dict(active=None,contracts=[],feedback=None) for a in ev.ARMS})
                self.data["blocks_state"].append(state);self.save()
                baseline,basefeedback=self.initial(block)
                for g in block["generations"]:
                    # Both revision attempts finish/freeze BEFORE any validation cases are materialized.
                    proposals={}
                    for arm in g["order"]:
                        proposals[arm]=self.revise(block,g,arm,state["arms"][arm],baseline,basefeedback)
                    for arm in g["order"][::-1]:
                        self.eval_and_decide(block,g,arm,state["arms"][arm],*proposals[arm])
            self.verify()
            self.data["state"]="COMPLETE";self.data["finished_utc"]=cli.now();self.save()
        except (KeyboardInterrupt,OSError,ValueError,RuntimeError,RecursionError) as e:
            try:
                self.verify()
            except Exception as integrity:
                # Do not erase suspect controller state. Record a separate abort.
                cli.write_json(self.out/"INTEGRITY-ABORT.json",dict(state="STOPPED",error=str(integrity),trigger=str(e),at=cli.now()))
                print("INTEGRITY ABORT:",integrity,file=sys.stderr);return 2
            self.data["state"]="STOPPED";self.data["stop_reason"]=str(e) or "interrupted"
            self.data["finished_utc"]=cli.now();self.save()
        print(self.data["state"]+": "+str(self.out/"REPORT.md"))
        return 0 if self.data["state"]=="COMPLETE" else 2

def audit(root):
    """Read-only independent regrading of a complete experiment. Never executes candidates."""
    root=root.expanduser().resolve()
    if (root/"INTEGRITY-ABORT.json").exists():raise ValueError("integrity abort present")
    ev.tree(root,200_000_000) # refuse linked/special records before path access
    data=json.loads(oracle.regular_bytes(root/"results.json"))
    def check(condition,message):
        if not condition:raise ValueError("AUDIT: "+message)
    check(data["state"]=="COMPLETE","only complete runs supported")
    check(data["package_hashes"]==verify_package(),"package hash mismatch")
    check(data["planned"]==ev.design(data["seed"],data["reps"],data["profile"]),"design mismatch")
    rows=data["rows"];by_id={r["id"]:r for r in rows}
    check(len(by_id)==len(rows)==9*data["reps"],"planned row count or duplicate")
    check(all(re.fullmatch(r"r[0-9]+-(?:baseline-calibration|g[12]-(?:ordinary|ucos)-(?:revision|evaluation))",r["id"]) for r in rows),"invalid row identifier")
    manifests=data["frozen_manifests"]
    check(set(x.name for x in (root/"frozen").iterdir())==set(manifests),"frozen archive inventory")
    for name,m in manifests.items():
        check(re.fullmatch(r"r[0-9]+-(?:baseline|g[12]-(?:ordinary|ucos))",name) and oracle.same_manifest(root/"frozen"/name,m),"frozen manifest "+name)
    threads=set();workspaces=set();actual_sessions=0;last_end=None
    def workspace(row):
        relative=Path(row["workspace"])
        check(len(relative.parts)==2 and relative.parts[0]=="workspaces" and re.fullmatch("[a-f0-9]{32}",relative.parts[1]),"invalid workspace path")
        return root/relative
    for row in rows:
        if "session" not in row:continue
        actual_sessions+=1
        s=row["session"]; path=workspace(row); log=root/"logs"/row["id"]
        check(path not in workspaces,"reused workdir");workspaces.add(path)
        check(s==json.loads(oracle.regular_bytes(log/"meta.json")),"meta mismatch "+row["id"])
        check(s["telemetry"]==cli.parse_telemetry(log/"events.jsonl"),"raw telemetry mismatch "+row["id"])
        ids=s["telemetry"]["thread_ids"]
        check(s["valid"] and s["exit_code"]==0 and len(ids)==1 and ids[0] not in threads and s["telemetry"]["turns"]==1 and not s["interrupted"] and not s["timed_out"],"invalid session "+row["id"])
        threads.update(ids)
        check(last_end is None or s["started_utc"]>=last_end,"session order overlap")
        last_end=s["finished_utc"]
        check(s["model"]==data["model"] and s["effort"]==data["effort"],"model configuration mismatch")
        command=s["command"]
        check("-C" in command,"missing workdir option")
        original=Path(command[command.index("-C")+1])
        check(original.parts[-2:]==Path(row["workspace"]).parts and command==cli.cmd_for(command[0],original,data["model"],data["effort"]),"CLI command flags or workdir mismatch")
        check(s["human_interventions"]==0,"recorded human input")
        check(s["protocol"]==(row["stage"]=="revision" and row.get("arm")=="ucos"),"wrong protocol treatment")
        if s["protocol"]:check(s["protocol_sha256"]==data["package_hashes"]["universal-chief-of-staff-v0.3.md"],"protocol hash mismatch")
    reconstructed=[];decisions=[];order=[];expected_frozen=set()
    def grade_row(row,cases,artifact):
        m=manifests[artifact]; has="test_reconcile.py" in m
        expected=ev.commands_for(cases,has)
        check(row["artifact"]==artifact and row["cases"]==cases and row["commands"]==expected,"probe design")
        path=workspace(row)
        actual=ev.grade_probe(path,cases,m,row["session"],has)
        check(actual==row["grade"],"probe grade mismatch "+row["id"])
        check((root/"logs"/row["id"]/"prompt.txt").read_text()==cli.prompt_for(ev.driver_task(expected),False),"probe prompt mismatch")
        return actual
    for block in data["planned"]:
        rep=block["rep"];baseline=f"r{rep}-baseline";expected_frozen.add(baseline)
        check(manifests[baseline]==ev.BASELINE_MANIFEST,"wrong initial seed artifact")
        row=by_id[baseline+"-calibration"];order.append(row["id"])
        cal=grade_row(row,block["calibration"],baseline)
        lookup={r["kind"]:r for r in cal["cases"]}
        check(cal["integrity"]["status"]=="PASS" and lookup["v2"]["status"]=="PASS" and all(
            lookup[k]["status"]=="FAIL" and "prior report changed" in lookup[k]["defects"] for k in ("unsupported","missing")),"calibration gate not reproduced")
        initial_feedback=ev.feedback(cal)
        state=dict(rep=rep,arms={a:dict(active=None,contracts=[],feedback=None) for a in ev.ARMS})
        for g in block["generations"]:
            generation=g["generation"];proposals={}
            for arm in g["order"]:
                name=f"r{rep}-g{generation}-{arm}";row=by_id[name+"-revision"];order.append(row["id"])
                st=state["arms"][arm];prev=st["active"] or baseline;path=workspace(row)
                check(row["previous"]==prev,"incorrect lineage")
                # Build initial protected tree independently from values the controller should have supplied.
                intended_feedback=initial_feedback if generation==1 else dict(initial_calibration=initial_feedback,prior_generation=st["feedback"])
                intended=dict(previous_version=prev,previous_active=st["active"] is not None,evidence=intended_feedback,
                              prior_contracts=st["contracts"],target=ev.TARGETS[generation])
                expected_protected={
                    "previous":dict(manifests[prev]),
                    "contracts":{n:oracle.sha(v) for n,v in ev.CONTRACTS[generation].items()},
                    "feedback.json":oracle.sha((json.dumps(intended,indent=2,ensure_ascii=False)+"\n").encode()),
                    "TASK.md":oracle.sha(ev.task_text(generation).encode()),
                }
                for c in g["development"]:
                    _,inputs,negative=ev.fixture(c);m={n:oracle.sha(v) for n,v in inputs.items()}
                    if negative:m["report.json"]=oracle.sha(ev.SENTINEL)
                    expected_protected["development/"+c["id"]]=m
                check(row["protected"]==expected_protected,"protected revision recipe mismatch")
                check((root/"logs"/row["id"]/"prompt.txt").read_text()==cli.prompt_for(ev.task_text(generation),arm=="ucos"),"revision prompt mismatch")
                gate,m=ev.revision_gate(path,expected_protected,generation,g["development"],row["session"],manifests[prev])
                check(gate==row["gate"] and m==row["manifest"],"revision gate mismatch")
                eligible=m is not None and (gate["status"]=="PASS" or gate["defects"]==["missing persisted regression suite"])
                if eligible:
                    check(manifests[name]==m,"candidate freeze mismatch");expected_frozen.add(name)
                proposals[arm]=(name,gate,name if eligible else None)
            for arm in g["order"][::-1]:
                name,gate,artifact=proposals[arm];row=by_id[name+"-evaluation"];order.append(row["id"])
                if artifact:grade=grade_row(row,g["holdouts"],artifact)
                else:
                    check(row.get("status")=="BLOCKED" and "session" not in row and row["grade"] is None,"unexpected blocked evaluation")
                    grade=None
                st=state["arms"][arm];decision=ev.decide(st["active"],artifact,gate,grade,generation)
                st["active"]=decision["after"];st["contracts"]=decision["contracts"];st["feedback"]=ev.feedback(grade,gate,decision)
                decisions.append(dict(rep=rep,generation=generation,arm=arm,proposal=name,decision=decision,evidence=st["feedback"]))
        reconstructed.append(state)
    check(expected_frozen==set(manifests),"unexpected frozen artifacts")
    check(order==[x["id"] for x in rows],"run order differs from plan")
    check(decisions==data["decisions"] and reconstructed==data["blocks_state"],"promotion ledger or active pointer mismatch")
    check((root/"REPORT.md").read_text()==report(data),"summary report mismatch")
    return dict(status="PASS",sessions=actual_sessions,planned_rows=len(rows),decisions=len(decisions),
                note="Read-only regrading; archived records are not cryptographically authenticated, isolation not proven.")

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="action",required=True)
    for action in ("plan","run"):
        q=s.add_parser(action)
        q.add_argument("--profile",choices=["smoke","standard"],default="smoke")
        q.add_argument("--seed",type=int,default=20261128)
        q.add_argument("--reps",type=int,default=1)
        if action=="run":
            q.add_argument("--out",type=Path,required=True);q.add_argument("--model",default="gpt-6.2-sol")
            q.add_argument("--effort",choices=["low","medium","high","xhigh"],default="low")
            q.add_argument("--timeout",type=int,default=600);q.add_argument("--codex-bin",default="codex")
            q.add_argument("--confirm-live",action="store_true");q.add_argument("--allow-inherited-instructions",action="store_true")
    q=s.add_parser("preflight");q.add_argument("--out",type=Path,required=True);q.add_argument("--codex-bin",default="codex")
    q=s.add_parser("pack");q.add_argument("results_dir",type=Path);q.add_argument("zip",type=Path)
    q=s.add_parser("report");q.add_argument("results",type=Path)
    q=s.add_parser("audit");q.add_argument("results_dir",type=Path)
    a=p.parse_args(argv)
    try:
        if a.action=="audit":print(json.dumps(audit(a.results_dir),indent=2));return 0
        if a.action=="pack":cli.pack(a.results_dir,a.zip);return 0
        if a.action=="report":print(report(json.loads(a.results.read_text())));return 0
        verify_package()
        if a.action=="preflight":
            _,version,inherited=cli.preflight(a.codex_bin,a.out.expanduser().resolve())
            print(json.dumps(dict(cli=version,integrity="PASS",potential_inherited_AGENTS=inherited,
                                  output_exists=a.out.expanduser().exists(),note="No inference or sandbox execution"),indent=2))
            return 1 if inherited or a.out.expanduser().exists() else 0
        if not 1<=a.reps<=10:p.error("reps must be 1..10")
        if a.action=="plan":
            print(json.dumps(dict(profile=a.profile,seed=a.seed,reps=a.reps,maximum_cli_sessions=9*a.reps,
                                  calibration_sessions=a.reps,revision_sessions=4*a.reps,evaluation_sessions=4*a.reps,
                                  evidence="fixed seed; held-outs generated after candidate freeze",
                                  design=ev.design(a.seed,a.reps,a.profile)),indent=2));return 0
        if not a.confirm_live:p.error("supply --confirm-live after inspecting the plan; uses real model sessions")
        if not 30<=a.timeout<=3600:p.error("timeout must be 30..3600 seconds per session")
        return Experiment(a).run()
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,KeyError,TypeError) as e:
        print("ERROR:",e,file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
