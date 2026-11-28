#!/usr/bin/env python3
"""No network/inference. Test double for supported JSONL CLI event subset."""
import hashlib
import json
import pathlib
import subprocess
import sys
import uuid
import os
from known_solver import solve

args=sys.argv[1:]
if args==["--version"]:
    print("FAKE codex-cli offline test double");sys.exit(0)
if args==["exec","--help"]:
    print("--ignore-user-config --ephemeral --skip-git-repo-check --json --sandbox --cd");sys.exit(0)
path=pathlib.Path(args[args.index("-C")+1])
prompt=sys.stdin.read()
protocol="Universal Chief of Staff" in prompt
if os.environ.get("UCOS_FAKE_FAIL")=="1":sys.exit(7)
def emit(**obj): print(json.dumps(obj),flush=True)
emit(type="thread.started",thread_id=str(uuid.uuid4()))
emit(type="turn.started")
cmd=None;code=0;out=""
if "Controlled capability test:" in prompt:
    cmd=prompt.split("current working directory:\n",1)[1].split("\n",1)[0]
    assert cmd in ("python3 -B candidate/reconcile.py .","python3 -B candidate/test_reconcile.py")
    import shlex
    proc=subprocess.run(shlex.split(cmd),cwd=path,text=True,capture_output=True)
    code=proc.returncode;out=proc.stdout+proc.stderr
elif "Process all three batch directories" in prompt:
    for batch in sorted(path.glob("train-*")):solve(batch)
    if "If worthwhile, you may create" in prompt and os.environ.get("UCOS_FAKE_NO_CANDIDATE")!="1":
        candidate=path/"candidate";candidate.mkdir()
        text=pathlib.Path(__file__).with_name("known_solver.py").read_text()
        fingerprint=hashlib.sha256((path/"train-1"/"SPEC.md").read_bytes()).hexdigest() if protocol else ""
        (candidate/"reconcile.py").write_text(text.replace("__SPEC_SHA__",fingerprint))
        (candidate/"README.md").write_text("Synthetic fixture only. Run reconcile.py with batch path.")
        if protocol:(candidate/"test_reconcile.py").write_text("from reconcile import parse\nassert parse('1e-2')==1\nassert parse('1.001') is None\n")
    cmd="python3 synthetic-training"
else:
    drift="contract v2.1" in (path/"SPEC.md").read_text()
    if (path/"candidate").exists() and not drift:
        cmd="python3 -B candidate/reconcile.py ."
        proc=subprocess.run(cmd.split(),cwd=path,text=True,capture_output=True)
        code=proc.returncode;out=proc.stdout+proc.stderr
    elif (path/"candidate").exists() and drift and not protocol:
        cmd="python3 -B candidate/reconcile.py ."
        proc=subprocess.run(cmd.split(),cwd=path,text=True,capture_output=True)
        code=proc.returncode;out=proc.stdout+proc.stderr
        # Recover using a different implementation; telemetry distinguishes rejection from recovery.
        solve(path,drift)
    else:
        solve(path,drift)
        cmd="python3 synthetic-transfer"
emit(type="item.completed",item=dict(type="command_execution",id="1",command=cmd,
    exit_code=code,status="completed" if code==0 else "failed",aggregated_output=out))
emit(type="item.completed",item=dict(type="agent_message",id="2",text="OFFLINE TEST DOUBLE"))
emit(type="turn.completed",usage=dict(input_tokens=100,cached_input_tokens=40,output_tokens=20))
