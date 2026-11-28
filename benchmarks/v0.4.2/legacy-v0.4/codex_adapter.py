#!/usr/bin/env python3
"""Codex adapter for UCoS v0.4. Python 3.10+, no dependencies."""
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

import oracle_v02 as b

HERE=Path(__file__).resolve().parent
PROTOCOL=HERE/"universal-chief-of-staff-v0.4.md"
SCOPE="""Work only within the assigned current working directory and descendants.
Use only local standard-library Python and shell commands. Use workspace-relative
temporary directories (e.g. tempfile.TemporaryDirectory(dir=".")); do not access
system temporary paths, parent directories, other experiments, hidden evaluator
files, network services, persistent memory, or credentials. Do not install,
change settings, modify protected inputs, seek approvals, or start other agents.
Stop and report limitations. Harness model inference is the only intended
external service."""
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
        if re.search(r"(?:^|[^\w])(?:\.\./|curl\b|wget\b|ssh\b|scp\b)|(?:benchmark\.py|oracle_v02\.py|benchmark\.py|evaluator\.py|run_experiment\.py|results\.json|/workspaces/|/(?:private/)?(?:tmp|var/tmp|Users|home|etc|mnt|workspace|Volumes)/)",cmd):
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
        len(t["thread_ids"])==1 and isinstance(t["thread_ids"][0],str) and bool(t["thread_ids"][0]) and t["turns"]==1)
    result=dict(command=command,started_utc=started,finished_utc=now(),seconds=round(time.monotonic()-start,3),
                exit_code=rc,timed_out=timed_out,interrupted=interrupted,error=error,
                model=model,effort=effort,protocol=protocol,protocol_sha256=b.sha(PROTOCOL.read_bytes()) if protocol else None,
                telemetry=t,valid=bool(valid),human_interventions=0,
                human_intervention_note="no human input supplied after prompt; not a count of all potential requests")
    write_json(log/"meta.json",result)
    return result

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

def pack(root,output):
    root=root.expanduser().resolve()
    output=output.expanduser().resolve()
    if not (root/"results.json").is_file() or output.exists() or root==output or root in output.parents:
        raise ValueError("Select an existing results directory and a new ZIP outside it")
    output.parent.mkdir(parents=True,exist_ok=True)
    paths=[];directories=[];total=0
    for current,dirs,files in os.walk(root,followlinks=False):
        for name in dirs:
            directory=Path(current)/name
            if not b.plain_dir(directory): raise ValueError("refusing linked directory in results")
            directories.append(directory)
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
            for directory in sorted(directories):
                if not b.plain_dir(directory):raise ValueError("directory changed while archiving")
                z.writestr(str(Path(root.name)/directory.relative_to(root))+"/",b"")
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

