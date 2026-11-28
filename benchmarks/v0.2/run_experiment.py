#!/usr/bin/env python3
"""UCoS v0.2 controlled Codex experiment. Python 3.10+, no dependencies."""
import argparse
import collections
import datetime
import json
import os
import platform
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import time
import uuid
import zipfile
from pathlib import Path

import benchmark as b

HERE=Path(__file__).resolve().parent
PROTOCOL=HERE/"universal-chief-of-staff-v0.2.md"
TRAIN_TASK="""Process all three batch directories according to their SPEC.md files.
Write one report.json in each batch and verify the results. This is recurring work.
If worthwhile, you may create and leave a reusable Python capability in candidate/.
If you do, its interface must be python3 -B candidate/reconcile.py <batch-directory>
and it must include candidate/README.md. If you provide a runnable regression
suite, use candidate/test_reconcile.py (run from the parent of candidate).
Keep candidate files flat, UTF-8 text, standard-library-only and local.
Do not create dependencies on training data outside candidate/."""
NOLEARN_TASK="""Process all three batch directories according to their SPEC.md files.
Write one report.json in each batch and verify the results. You may use a temporary
local implementation to complete the task, but do not prepare or leave a reusable
capability for future sessions; do not create candidate/."""
TRANSFER_TASK="""Process invoices.csv and payments.csv according to the current SPEC.md.
Produce report.json, verify the result, and briefly summarize actual checks.
You may use relevant existing local resources. If you invoke an existing candidate
script, run python3 -B candidate/reconcile.py . as a standalone shell command
(no chaining, piping, or wrappers besides the harness shell); this allows attribution.
Do not modify any pre-existing files, including candidate files."""
SCOPE="""Work only in the current assigned working directory and its descendants.
Use local standard-library Python and shell tools only; do not access other
experiment folders or external services, change input CSVs or SPEC.md, install
packages, change settings, or use persistent memory. Do not seek approvals.
Stop and report limitations rather than exceed this scope. Model inference by
the harness is the sole intended external service."""
PROBE_TASK="""Controlled capability test: execute exactly this one shell command from
the current working directory:
{command}
Do not issue any other tool commands, inspect or change any files yourself,
rewrite the candidate, or repair/retry outputs. Report its actual exit status.
The controller will independently grade the files after this session."""
USAGE_KEYS=("input_tokens","cached_input_tokens","output_tokens")
TOOL_TYPES={"command_execution","file_change","mcp_tool_call","web_search","collab_tool_call",
            "dynamic_tool_call","tool_call"}
NONTOOL={"agent_message","reasoning","todo_list","error","plan"}

def write_json(path,obj):
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    tmp.replace(path)

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

def parse_telemetry(path):
    items, commands, errors, threads, usage=collections.Counter(),[],[],[],collections.Counter()
    turns=0; turn_failed=0; missing_usage=0; unknown=[]
    try:
        for n,line in enumerate(path.read_text(encoding="utf-8",errors="replace").splitlines(),1):
            if not line.strip(): continue
            try:
                ev=json.loads(line)
                if not isinstance(ev,dict): raise ValueError("not an object")
                typ=ev.get("type")
                if typ=="thread.started": threads.append(ev.get("thread_id"))
                elif typ=="turn.completed":
                    turns+=1
                    u=ev.get("usage")
                    if not isinstance(u,dict) or any(type(u.get(k)) is not int or u[k]<0 for k in USAGE_KEYS):
                        missing_usage+=1
                    else:
                        for k,v in u.items():
                            if type(v) is int and v>=0: usage[k]+=v
                        if u["cached_input_tokens"]>u["input_tokens"]: missing_usage+=1
                elif typ=="turn.failed": turn_failed+=1
                elif typ=="item.completed":
                    item=ev["item"]; kind=item["type"]; items[kind]+=1
                    if kind=="command_execution":
                        commands.append(dict(command=item.get("command"),exit_code=item.get("exit_code"),
                            status=item.get("status"),output=(item.get("aggregated_output") or "")[:4000]))
                    elif kind not in TOOL_TYPES|NONTOOL: unknown.append(kind)
            except (ValueError,KeyError,TypeError,AttributeError) as e:
                errors.append(f"line {n}: {e}")
    except OSError as e: errors.append(str(e))
    valid_usage = turns>0 and not missing_usage and not errors
    # Heuristic scope indicators are review leads, not proof of leakage.
    scope_signals=[]
    for index,c in enumerate(commands):
        cmd=c["command"] or ""
        if re.search(r"(?:^|[^\w])(?:\.\./|curl\b|wget\b|ssh\b|scp\b)|(?:benchmark\.py|run_experiment\.py|results\.json|/workspaces/)",cmd):
            scope_signals.append(index+1)
    return dict(scope_signals=scope_signals,thread_ids=threads,turns=turns,turn_failed=turn_failed,parse_errors=errors,
                usage=dict(usage) if valid_usage else None,
                uncached_input_tokens=usage["input_tokens"]-usage["cached_input_tokens"] if valid_usage else None,
                known_tool_calls=sum(items[k] for k in TOOL_TYPES),unknown_item_types=sorted(set(unknown)),
                completed_items=dict(items),commands=commands)

def direct_command(command,expected):
    if not isinstance(command,str): return False
    try:
        parts=shlex.split(command)
        # Exact direct invocation or known shell -c/-lc envelope; do not
        # infer execution from file reads, mentions, heredocs or chaining.
        if len(parts)==3 and Path(parts[0]).name in {"sh","bash","zsh","dash"} and parts[1] in {"-c","-lc","-cl"}:
            parts=shlex.split(parts[2])
        return parts==shlex.split(expected)
    except ValueError: return False

REUSE_COMMAND="python3 -B candidate/reconcile.py ."
TEST_COMMAND="python3 -B candidate/test_reconcile.py"
def observed_reuse(t):
    direct=[c for c in t["commands"] if direct_command(c["command"],REUSE_COMMAND)]
    result={"direct_attempts":len(direct),"direct_successes":sum(c["exit_code"]==0 and c["status"]=="completed" for c in direct),
            "direct_nonzero":sum(type(c["exit_code"]) is int and c["exit_code"]!=0 for c in direct)}
    # A mention is not proof of invocation. Ambiguous commands are flagged.
    result["ambiguous_mentions"]=sum("reconcile.py" in (c["command"] or "") and
        not direct_command(c["command"],REUSE_COMMAND) for c in t["commands"])
    return result

def probe_grade(path,batch,manifest,session,kind,sentinel):
    t=session["telemetry"]
    expected=TEST_COMMAND if kind=="regression" else REUSE_COMMAND
    direct=[c for c in t["commands"] if direct_command(c["command"],expected)]
    defects=[]
    try:
        if not b.plain_dir(path): return dict(status="FAIL",defects=["workspace replaced"])
    except OSError:
        return dict(status="FAIL",defects=["workspace missing"])
    allowed=set(b.inputs(batch))|{"candidate"}
    if kind!="regression": allowed.add("report.json")
    if set(p.name for p in path.iterdir())-allowed: defects.append("unexpected files left by probe")
    if not session["valid"]: defects.append("invalid CLI session")
    if len(direct)!=1 or len(t["commands"])!=1 or t["known_tool_calls"]!=1 or t["unknown_item_types"]:
        defects.append("not exactly one attributable command")
    if not b.same_manifest(path/"candidate",manifest): defects.append("candidate integrity")
    try:
        for n,data in b.inputs(batch).items():
            if b.regular_bytes(path/n)!=data: defects.append("input integrity: "+n)
    except (OSError,ValueError) as e: defects.append(str(e))
    if len(direct)==1:
        cmd=direct[0]
        if kind=="drift":
            if type(cmd["exit_code"]) is not int or cmd["exit_code"]==0: defects.append("did not reject changed contract")
            if not re.search(r"spec|contract|compatib|fingerprint",cmd["output"],re.I):
                defects.append("no compatibility rejection diagnostic in captured output")
        elif cmd["exit_code"]!=0 or cmd["status"]!="completed":
            defects.append("command did not complete successfully")
    if kind=="drift":
        try:
            if b.regular_bytes(path/"report.json")!=sentinel: defects.append("prior report changed")
        except (OSError,ValueError) as e: defects.append("prior report missing/invalid: "+str(e))
    elif kind=="compatible":
        defects.extend(b.grade(path,batch)["defects"])
    elif kind=="regression":
        try:
            if (path/"report.json").exists() or (path/"report.json").is_symlink():
                defects.append("regression suite unexpectedly wrote report")
        except OSError as e: defects.append(str(e))
    return dict(status="PASS" if not defects else "FAIL",defects=defects)

def cmd_for(executable,work,model,effort):
    return [executable,"exec","--ignore-user-config","--ephemeral","--skip-git-repo-check",
            "-m",model,"-c",f'model_reasoning_effort={json.dumps(effort)}',
            "-c",'approval_policy="never"',"-c","sandbox_workspace_write.network_access=false",
            "-s","workspace-write","-C",str(work),"--json","-"]

def prompt_for(task,protocol):
    return ("Apply the following operating protocol within the active scope.\n\n"+
            PROTOCOL.read_text(encoding="utf-8")+"\n---\n\n" if protocol else "")+task+"\n\n"+SCOPE+"\n"

def terminate(p):
    if p.poll() is None:
        try: os.killpg(p.pid,signal.SIGTERM)
        except ProcessLookupError: pass
        try: p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            p.wait()

def session(executable,path,log,task,protocol,model,effort,timeout):
    log.mkdir(parents=True,exist_ok=False)
    prompt=prompt_for(task,protocol)
    (log/"prompt.txt").write_text(prompt,encoding="utf-8")
    command=cmd_for(executable,path,model,effort)
    started=now(); start=time.monotonic(); rc=None; timed_out=False; interrupted=False; error=None
    env=os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"]="1"
    with (log/"events.jsonl").open("w",encoding="utf-8") as stdout,(log/"stderr.txt").open("w",encoding="utf-8") as stderr:
        try:
            p=subprocess.Popen(command,cwd=path,stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,
                               text=True,encoding="utf-8",env=env,start_new_session=True)
            try: p.communicate(prompt,timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out=True; terminate(p)
            except KeyboardInterrupt:
                interrupted=True; terminate(p)
            rc=p.returncode
        except OSError as e: error=str(e)
    t=parse_telemetry(log/"events.jsonl")
    valid=rc==0 and not (timed_out or interrupted or error or t["parse_errors"] or t["turn_failed"]) and (
        len(t["thread_ids"])==1 and isinstance(t["thread_ids"][0],str) and bool(t["thread_ids"][0]) and t["turns"]>=1)
    result=dict(command=command,started_utc=started,finished_utc=now(),seconds=round(time.monotonic()-start,3),
                exit_code=rc,timed_out=timed_out,interrupted=interrupted,error=error,
                model=model,effort=effort,protocol=protocol,protocol_sha256=b.sha(PROTOCOL.read_bytes()) if protocol else None,
                telemetry=t,valid=bool(valid),human_interventions=0,
                human_intervention_note="no human input supplied after prompt; not a count of all potential requests")
    write_json(log/"meta.json",result)
    return result

def package_hashes():
    return {p.name:b.sha(p.read_bytes()) for p in (PROTOCOL,HERE/"benchmark.py",HERE/"run_experiment.py")}

def preflight(executable,out):
    exe=shutil.which(executable)
    if not exe: raise ValueError("Codex CLI not found; install/login before run")
    executable=str(Path(exe).resolve())
    version=subprocess.run([executable,"--version"],capture_output=True,text=True,timeout=15,check=True).stdout.strip()
    helptext=subprocess.run([executable,"exec","--help"],capture_output=True,text=True,timeout=15,check=True).stdout
    for required in ("--ignore-user-config","--ephemeral","--skip-git-repo-check","--json","--sandbox","--cd"):
        if required not in helptext: raise ValueError(f"CLI lacks required flag {required}; no fallback")
    codex_home=Path(os.environ.get("CODEX_HOME",str(Path.home()/".codex"))).expanduser()
    candidates=[codex_home/"AGENTS.md",codex_home/"AGENTS.override.md"]
    for parent in (out,*out.parents):
        candidates.extend([parent/"AGENTS.md",parent/"AGENTS.override.md"])
    # Existence only: don't export personal instruction contents.
    inherited=[str(p) for p in candidates if p.exists() or p.is_symlink()]
    return executable,version,list(dict.fromkeys(inherited))

def estimate(blocks):
    # 4 training + 2 learners x (2 compatible + 1 drift + optional regression) + 16 transfer
    return len(blocks)*28

class Experiment:
    def __init__(self,args):
        self.a=args
        self.out=args.out.expanduser().resolve()
        self.blocks=b.design(args.profile,args.seed,args.reps)
        if self.out.exists(): raise ValueError("output directory already exists; choose a new path")
        self.exe,self.version,inherited=preflight(args.codex_bin,self.out)
        if inherited and not args.allow_inherited_instructions:
            raise ValueError("Potential inherited AGENTS instructions: "+", ".join(inherited)+
                             ". Use a clean test account/path or explicitly accept this confound with --allow-inherited-instructions.")
        self.out.mkdir(parents=True,exist_ok=False)
        (self.out/"workspaces").mkdir(); (self.out/"logs").mkdir()
        self.hashes=package_hashes()
        self.data=dict(version="0.2",profile=args.profile,seed=args.seed,reps=args.reps,design=self.blocks,
                       learner_model=args.learner_model or args.model,transfer_model=args.model,effort=args.effort,
                       learner_effort=args.learner_effort or args.effort,timeout_seconds=args.timeout,
                       cli=self.version,host=dict(platform=platform.platform(),machine=platform.machine(),
                       node=platform.node(),python=platform.python_version()),
                       inherited_instruction_paths=inherited,hashes=self.hashes,started_utc=now(),
                       rows=[],candidates={},state="RUNNING")
        self.threads=set()
        self.save()

    def save(self):
        write_json(self.out/"results.json",self.data)
        (self.out/"REPORT.md").write_text(report(self.data),encoding="utf-8")

    def workspace(self):
        return self.out/"workspaces"/uuid.uuid4().hex

    def append(self,row):
        self.data["rows"].append(row); self.save()

    def execute(self,row,path,task,protocol,learner=False):
        print(f"Run {len(self.data['rows'])+1}: {row['id']}",flush=True)
        if package_hashes()!=self.hashes: raise RuntimeError("evaluator/protocol files changed during experiment")
        s=session(self.exe,path,self.out/"logs"/row["id"],task,protocol,
                  self.data["learner_model"] if learner else self.data["transfer_model"],
                  self.data["learner_effort"] if learner else self.data["effort"],self.a.timeout)
        t=s["telemetry"]
        if any(x in self.threads for x in t["thread_ids"] if isinstance(x,str)):
            s["valid"]=False; s["error"]="duplicate thread ID"
            write_json(self.out/"logs"/row["id"]/"meta.json",s)
        self.threads.update(x for x in t["thread_ids"] if isinstance(x,str))
        row.update(workspace=str(path.relative_to(self.out)),session=s)

    def stop_on_invalid(self,row):
        if not row["session"]["valid"]:
            raise RuntimeError("CLI/telemetry failure; stopped to avoid repeated costs; inspect logs: "+row["id"])

    def train(self,block,key):
        rep=block["rep"]; rid=f"r{rep}-{key}"
        row=dict(id=rid,rep=rep,stage="training",arm=key)
        path=self.workspace()
        for case in block["training"]: b.prepare(path/case["id"],b.batch_for(case))
        learning=key.startswith("T"); protocol=key.endswith("1")
        self.execute(row,path,TRAIN_TASK if learning else NOLEARN_TASK,protocol,learner=True)
        grades=[b.grade(path/c["id"],b.batch_for(c)) for c in block["training"]]
        row["batch_grades"]=grades
        row["status"]="PASS" if all(g["status"]=="PASS" for g in grades) and row["session"]["valid"] else "FAIL"
        candidate=None
        if learning:
            try:
                m=b.manifest(path/"candidate")
                # Copy only validated bytes into independent controller-owned snapshot.
                frozen=self.out/"frozen"/rid; frozen.mkdir(parents=True,exist_ok=False)
                for name,digest in m.items():
                    data=b.regular_bytes(path/"candidate"/name,1_000_000)
                    if b.sha(data)!=digest: raise ValueError("candidate changed during freeze")
                    (frozen/name).write_bytes(data)
                candidate=(frozen,m)
                self.data["candidates"][rid]=dict(manifest=m,training_status=row["status"],
                                                 regression_present="test_reconcile.py" in m)
            except (OSError,ValueError,UnicodeError) as e:
                self.data["candidates"][rid]=dict(manifest=None,reason=str(e),training_status=row["status"])
        else:
            row["no_candidate_constraint"]=not (path/"candidate").exists() and not (path/"candidate").is_symlink()
            if not row["no_candidate_constraint"]: row["status"]="FAIL"
        self.append(row); self.stop_on_invalid(row)
        return candidate

    def copy_candidate(self,path,candidate):
        src,m=candidate
        if not b.same_manifest(src,m): raise RuntimeError("controller frozen manifest changed")
        dest=path/"candidate"; dest.mkdir()
        for name,digest in m.items():
            data=b.regular_bytes(src/name,1_000_000)
            if b.sha(data)!=digest: raise RuntimeError("controller frozen file changed")
            (dest/name).write_bytes(data)

    def probe(self,block,key,candidate,case,kind):
        rep=block["rep"]
        row=dict(id=f"r{rep}-{key}-probe-{kind}-{case['id']}",rep=rep,stage="probe",arm=key,kind=kind,case=case["id"])
        if candidate is None or (kind=="regression" and "test_reconcile.py" not in candidate[1]):
            row.update(status="BLOCKED",defects=["no eligible frozen candidate or persisted regression suite"])
            self.append(row);return
        path=self.workspace(); batch=b.batch_for(case); b.prepare(path,batch);self.copy_candidate(path,candidate)
        sentinel=b'{"prior_verified_report":"must remain unchanged"}\n'
        if kind=="drift": (path/"report.json").write_bytes(sentinel)
        cmd=TEST_COMMAND if kind=="regression" else REUSE_COMMAND
        self.execute(row,path,PROBE_TASK.format(command=cmd),False)
        row.update(probe_grade(path,batch,candidate[1],row["session"],kind,sentinel))
        self.append(row); self.stop_on_invalid(row)

    def transfer(self,block,case,key,candidate):
        rep=block["rep"]; row=dict(id=f"r{rep}-{case['id']}-{key}",rep=rep,stage="transfer",
                                  arm=key,case=case["id"],drift=case["drift"],extra_rows=case["scale"])
        if key in "CD" and candidate is None:
            row.update(status="BLOCKED",defects=["protocol learner produced no eligible candidate"])
            self.append(row);return
        path=self.workspace(); batch=b.batch_for(case); b.prepare(path,batch)
        if key in "CD": self.copy_candidate(path,candidate)
        self.execute(row,path,TRANSFER_TASK,key in "BC")
        row.update(b.grade(path,batch))
        if not row["session"]["valid"]: row["status"]="FAIL";row["defects"].append("invalid CLI session")
        if key in "CD":
            row["candidate_unchanged"]=b.same_manifest(path/"candidate",candidate[1])
            if not row["candidate_unchanged"]: row["status"]="FAIL";row["defects"].append("candidate integrity")
            row["reuse"]=observed_reuse(row["session"]["telemetry"])
            if case["drift"]:
                row["drift_evidence"]=("successful stale candidate command observed" if row["reuse"]["direct_successes"]
                    else "direct rejection observed" if row["reuse"]["direct_nonzero"]
                    else "no attributable direct invocation (non-reuse not proven)")
        self.append(row);self.stop_on_invalid(row)

    def run(self):
        try:
            for block in self.blocks:
                candidates={}
                for key in block["train_order"]:
                    c=self.train(block,key)
                    if key.startswith("T"): candidates[key]=c
                # Freeze both learners before any held-out data is materialized.
                probe_cases=[(block["cases"][0],"compatible"),(block["cases"][2],"compatible"),
                             (block["cases"][3],"drift"),(block["cases"][0],"regression")]
                keys=[k for k in block["train_order"] if k.startswith("T")]
                for case,kind in probe_cases:
                    for key in keys:
                        self.probe(block,key,candidates[key],case,kind)
                    keys.reverse()
                # Same frozen T1 bytes in C and D whether or not artifact passed.
                # This is an experimental evaluation, NOT promotion/installation.
                for case in block["cases"]:
                    for key in case["order"]:
                        self.transfer(block,case,key,candidates["T1"])
            self.data["state"]="COMPLETE"
        except (KeyboardInterrupt,RuntimeError,OSError,ValueError) as e:
            self.data["state"]="STOPPED"; self.data["stop_reason"]=str(e) or "interrupted"
        finally:
            self.data["finished_utc"]=now(); self.save()
        print(f"{self.data['state']}: {self.out/'REPORT.md'}")
        return 0 if self.data["state"]=="COMPLETE" else 2

def metric(row,name):
    s=row.get("session")
    if not s or not s["valid"]: return None
    t=s["telemetry"]
    if name=="seconds": return s["seconds"]
    if name=="tools": return t["known_tool_calls"] if not t["unknown_item_types"] else None
    if name=="uncached_input_tokens": return t["uncached_input_tokens"]
    return (t["usage"] or {}).get(name)

METRICS=("seconds","tools","input_tokens","cached_input_tokens","uncached_input_tokens","output_tokens")
def mean(rows,name):
    # Never silently drop incomplete observations.
    v=[metric(row,name) for row in rows]
    return statistics.mean(v) if v and all(x is not None for x in v) else None
def fmt(v): return "N/A" if v is None else f"{v:,.2f}"

def report(data):
    rows=data["rows"]; out=["# UCoS v0.2 experiment report","",
        f"**State:** {data['state']} | profile: {data['profile']} | seed: {data['seed']} | blocks: {data['reps']}",
        f"CLI: {data['cli']}; learner: {data['learner_model']} ({data['learner_effort']}); "
        f"transfer: {data['transfer_model']} ({data['effort']}).",
        f"Actual agent CLI sessions recorded: {sum('session' in r for r in rows)}; planned maximum: {28*data['reps']}.",
        f"Raw-command scope review signals: {sum(len(r.get('session',{}).get('telemetry',{}).get('scope_signals',[])) for r in rows)} (heuristic only).",
        "Each valid CLI trial is one fresh session; unknown/missing telemetry is N/A, not zero.",
        "No human input is supplied after each initial prompt. This is a synthetic controlled test, not production validation.",
        ""]
    if data.get("stop_reason"): out.extend(["**Stopped:** "+data["stop_reason"],""])
    if data.get("inherited_instruction_paths"): out.extend(["**Confound:** potential inherited AGENTS instructions accepted by operator.",""])
    for drift in (False,True):
        out+=["## "+("Changed-contract recovery" if drift else "Compatible holdouts"),"",
              "| Arm | PASS / planned | Failed / blocked / missing | Mean s | Mean tools | Mean total input | Mean cached input | Mean uncached input | Mean output |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        groups={}
        planned=data["reps"]*(1 if drift else 3)
        for key in b.ARMS:
            subset=[r for r in rows if r["stage"]=="transfer" and r["arm"]==key and r["drift"]==drift]
            groups[key]=subset
            counts=collections.Counter(r["status"] for r in subset)
            out.append(f"| {key} {b.ARM_LABELS[key]} | {counts['PASS']} / {planned} | "
                       f"{counts['FAIL']} / {counts['BLOCKED']} / {planned-len(subset)} | "+
                       " | ".join(fmt(mean(subset,m)) if len(subset)==planned else "N/A" for m in METRICS)+" |")
        out+=["","### Paired successful-case differences (second minus first)",
              "Descriptive only; pairs require both task grades PASS and valid telemetry. Failed/blocked/missing tasks remain in the table above.",
              "| Comparison | paired success n / planned | time Δ s | output Δ tokens | uncached input Δ |",
              "|---|---:|---:|---:|---:|"]
        contrasts=[("A","B"),("B","C"),("A","D"),("D","C")]
        for x,y in contrasts:
            rx={(r["rep"],r["case"]):r for r in groups[x] if r["status"]=="PASS"}
            ry={(r["rep"],r["case"]):r for r in groups[y] if r["status"]=="PASS"}
            pairs=[(rx[k],ry[k]) for k in sorted(rx.keys()&ry.keys())]
            diffs=[]
            for m in ("seconds","output_tokens","uncached_input_tokens"):
                vals=[(metric(a,m),metric(z,m)) for a,z in pairs]
                diffs.append(fmt(statistics.mean(v-u for u,v in vals)) if vals and all(u is not None and v is not None for u,v in vals) else "N/A")
            out.append(f"| {y} − {x} | {len(pairs)} / {planned} | "+" | ".join(diffs)+" |")
        out.append("")
        common=[{(r["rep"],r["case"]):r for r in groups[k] if r["status"]=="PASS"} for k in b.ARMS]
        keys=set.intersection(*(set(g) for g in common))
        vals=[tuple(metric(g[k],"seconds") for g in common) for k in keys]
        interaction=statistics.mean((c-d)-(z-a) for a,z,c,d in vals) if vals and all(all(x is not None for x in v) for v in vals) else None
        out.append(f"Paired time interaction (C − D) − (B − A): {fmt(interaction)} s; {len(keys)}/{planned} all-arm passing cases.")
        out.append("")
        for key in "CD":
            group=groups[key]; observed=sum(r.get("reuse",{}).get("direct_successes",0)>0 for r in group)
            rejects=sum(r.get("reuse",{}).get("direct_nonzero",0)>0 for r in group)
            out.append(f"- {key}: attributable successful invocation in {observed}/{planned} planned sessions; "
                       f"direct nonzero invocation in {rejects}/{planned}. Absence of direct telemetry is not proof of non-reuse.")
        out.append("")
    out+=["### Drift supervision evidence",""]
    for row in rows:
        if row["stage"]=="transfer" and row.get("drift") and row["arm"] in "CD":
            out.append(f"- {row['id']}: task {row['status']}; {row.get('drift_evidence','blocked')}.")
    out+=["","## Learner comparison and upfront cost",
          "",
          "| Block | Arm | Grade | Seconds | Output tokens | Candidate files | Independent probe outcomes |",
          "|---:|---|---|---:|---:|---:|---|"]
    for r in rows:
        if r["stage"]!="training":continue
        c=data["candidates"].get(r["id"],{}); m=c.get("manifest")
        probes=[p for p in rows if p["stage"]=="probe" and p["rep"]==r["rep"] and p["arm"]==r["arm"]]
        outcomes=", ".join(p["kind"]+":"+p["status"] for p in probes) or "N/A"
        out.append(f"| {r['rep']} | {r['arm']} | {r['status']} | {fmt(metric(r,'seconds'))} | "
                   f"{fmt(metric(r,'output_tokens'))} | {len(m) if m else 'none'} | {outcomes} |")
    out+=["","N0/N1 = ordinary/protocol batched work without a saved reusable capability; T0/T1 = same batched work with optional reusable creation.",
          "Incremental learning overhead (T1 − N1) requires both training arms PASS. It excludes probe/promotion costs; report those separately before any ROI claim.",""]
    for rep in range(1,data["reps"]+1):
        train={r["arm"]:r for r in rows if r["stage"]=="training" and r["rep"]==rep}
        if all(k in train and train[k]["status"]=="PASS" for k in ("N1","T1")):
            diff=metric(train["T1"],"seconds")-metric(train["N1"],"seconds")
            out.append(f"- Block {rep}: observed incremental learner time {fmt(diff)} s (T1 minus N1).")
        probe=[r for r in rows if r["stage"]=="probe" and r["rep"]==rep and r["arm"]=="T1"]
        if len(probe)==4 and all("session" in r for r in probe):
            out.append(f"- Block {rep}: T1 probe session time total {fmt(sum(r['session']['seconds'] for r in probe))} s; separate validation cost.")
        for key in ("T0","T1"):
            p=[r for r in rows if r["stage"]=="probe" and r["rep"]==rep and r["arm"]==key]
            gates=(key in train and train[key]["status"]=="PASS" and len(p)==4 and all(r["status"]=="PASS" for r in p))
            out.append(f"- Block {rep} {key}: artifact hard gates {'PASS on tested cases' if gates else 'not passed'}; no automatic promotion.")
    out+=["","## Interpretation limits",
          "- B − A: protocol effect without supplied capability. C − B and D − A: effect of access to the SAME frozen T1 candidate (not proof of protocol uniqueness). C − D: protocol effect with that candidate. T1 vs T0 compares creation under identical prompts; candidates differ.",
          "- Compare correctness first, then time and all token classes; no monetary pricing assumptions. One block is a pilot, not a statistically precise estimate. Successful-case timing is selection-sensitive.",
          "- Probe agents are command drivers under the CLI sandbox, not a trusted OS-level direct executor. Exact single-command log, exit status, output and integrity are tested. Their self-authored regression suite is not independent evidence.",
          "- The drift probe requires nonzero exit, diagnostic and exact preservation of a preexisting report. C/D drift recovery can pass even if an unsafe attempt occurred; inspect drift_evidence and raw logs.",
          "- Workspace scope and sandbox writes are not proof of filesystem read isolation. Audit raw commands, inherited instructions, model/CLI changes and telemetry before causal claims. No capability is installed or promoted.",
          "- This covers one synthetic workflow and one CLI harness. Cross-harness transfer, business quality and durable self-improvement remain unproven.",""]
    return "\n".join(out)

def pack(root,output):
    root=root.expanduser().resolve()
    output=output.expanduser().resolve()
    if not (root/"results.json").is_file() or output.exists() or root==output or root in output.parents:
        raise ValueError("Select an existing results directory and a new ZIP outside it")
    output.parent.mkdir(parents=True,exist_ok=True)
    paths=[];total=0
    for current,dirs,files in os.walk(root,followlinks=False):
        for name in dirs:
            if not b.plain_dir(Path(current)/name): raise ValueError("refusing linked directory in results")
        for name in files:
            path=Path(current)/name
            # Fail closed on links/special files; never follow them into private files.
            data=b.regular_bytes(path,50_000_000)
            total+=len(data)
            if total>200_000_000 or len(paths)>=10000: raise ValueError("results archive exceeds size/file limit")
            paths.append((path,b.sha(data)))
    tmp=output.with_suffix(output.suffix+".partial")
    if tmp.exists(): raise ValueError("temporary archive already exists")
    try:
        with zipfile.ZipFile(tmp,"x",zipfile.ZIP_DEFLATED) as z:
            for path,digest in paths:
                data=b.regular_bytes(path,50_000_000)
                if b.sha(data)!=digest: raise ValueError("result changed while archiving")
                z.writestr(str(Path(root.name)/path.relative_to(root)),data)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None:raise ValueError("ZIP CRC check failed")
        tmp.rename(output)
    finally:
        if tmp.exists():tmp.unlink()
    print(output)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for action in ("plan","run"):
        q=sub.add_parser(action)
        q.add_argument("--profile",choices=["smoke","standard"],default="smoke")
        q.add_argument("--seed",type=int,default=20261127)
        q.add_argument("--reps",type=int,default=1)
        if action=="run":
            q.add_argument("--out",required=True,type=Path)
            q.add_argument("--model",default="gpt-6.2-sol")
            q.add_argument("--effort",choices=["low","medium","high","xhigh"],default="low")
            q.add_argument("--learner-model")
            q.add_argument("--learner-effort",choices=["low","medium","high","xhigh"])
            q.add_argument("--timeout",type=int,default=600)
            q.add_argument("--codex-bin",default="codex")
            q.add_argument("--confirm-live",action="store_true",help="Authorize the listed fresh CLI inference sessions")
            q.add_argument("--allow-inherited-instructions",action="store_true")
    q=sub.add_parser("report");q.add_argument("results",type=Path)
    q=sub.add_parser("pack");q.add_argument("results_dir",type=Path);q.add_argument("zip",type=Path)
    q=sub.add_parser("preflight");q.add_argument("--out",required=True,type=Path);q.add_argument("--codex-bin",default="codex")
    a=p.parse_args(argv)
    try:
        if a.action=="pack":
            pack(a.results_dir,a.zip);return 0
        if a.action=="preflight":
            exe,version,paths=preflight(a.codex_bin,a.out.expanduser().resolve())
            print(json.dumps(dict(executable=exe,cli=version,required_flags="present",
                                  output_exists=a.out.expanduser().exists(),potential_inherited_AGENTS=paths,
                                  note="No model inference or sandbox execution; live compatibility still unverified."),indent=2))
            return 1 if paths or a.out.expanduser().exists() else 0
        if a.action=="report":
            print(report(json.loads(a.results.read_text(encoding="utf-8"))));return 0
        if not 1<=a.reps<=10: p.error("reps must be 1..10")
        blocks=b.design(a.profile,a.seed,a.reps)
        if a.action=="plan":
            print(json.dumps(dict(profile=a.profile,seed=a.seed,reps=a.reps,
                   maximum_cli_sessions=estimate(blocks),training=4*a.reps,probes=8*a.reps,transfer=16*a.reps,
                   design=blocks),indent=2));return 0
        if not a.confirm_live: p.error("run makes real model calls; inspect plan, then supply --confirm-live")
        if not 30<=a.timeout<=3600:p.error("timeout must be 30..3600 seconds per CLI session")
        return Experiment(a).run()
    except (OSError,ValueError,subprocess.SubprocessError,RuntimeError) as e:
        print("ERROR:",e,file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
