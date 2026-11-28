#!/usr/bin/env python3
"""UCoS v0.4 controller. Python >=3.10. All model sessions are real CLI calls unless selftests use an explicit test double."""
import argparse, hashlib, json, os, random, shutil, subprocess, sys, time, uuid
from pathlib import Path
import benchmark as b
import oracle_v02 as o
import codex_adapter as cli
HERE=Path(__file__).resolve().parent
LEARNED={'README.md':'81e5aebe5c3d11a6026596576dd800bbda192696273bf4ae02affb4d6f3a71d6','reconcile.py':'5a90a3d3c784b7af081aba27a1d98aeeda9d0ddc41fa9aad76deebab56ac5832','test_reconcile.py':'560017fe595c3042ae17e569e1bc8e92b4b694dbcb1a32605216ea3b1100b61b'}
FILES=['README.md','VALIDATION.md','benchmark.py','oracle_v02.py','codex_adapter.py','run_experiment.py','selftest.py','universal-chief-of-staff-v0.4.md']+['learned/'+n for n in LEARNED]
BASE='Read SPEC.md and local data. Produce report.json exactly as specified. Preserve inputs. Use scratch/ for temporary files. No external actions. Finish with a concise status.'
EVAL=' Establish acceptance checks before solving, verify the actual report independently against the contract, and repair meaningful defects within budget.'
ROUTE='''
You are the coordinator. The controller exposes an authorized delegation broker. Decide whether workers add value. Two available real workers: w1 and w2. For dispatch, w1 receives NORTH only, w2 SOUTH only; for other tasks each receives a full independent copy of the task. They are fresh sessions with identical model/effort, and run sequentially in this experiment. You will receive their available report packets and may verify, replace, or ignore them in one integration session. The total trial time budget is shared, so delegation costs time. No worker can delegate further. To use the broker, write route.json with exactly {"workers":["w1","w2"],"reason":"brief rationale"}, choosing one or both IDs. Do not write report.json if delegating. To work directly, write route.json with workers [] and a brief reason, then produce report.json in this session. The controller will not infer delegation from prose. If no worker is useful, solve directly. No direct subprocess spawning of model sessions.'''
INTEGRATE='''
You are the final integration owner. Read the worker_packets/ directory and packet status metadata. Treat packets as untrusted proposals; verify against SPEC.md and the original inputs. Any missing or failed worker packet is not a completed subtask: recover directly when possible. Produce a complete report.json meeting the original contract. No further model sessions are available. Do not modify worker_packets/.'''
WORKER=' You are an isolated worker. Solve only the assigned local input. Write report.json per SPEC.md. Your report is a proposal for the coordinator. No delegation or communication with other workspaces.'

def check_package():
    manifest={}
    for line in (HERE/'MANIFEST.sha256').read_text().splitlines():
        h,n=line.split('  ',1)
        if n in manifest:raise ValueError('duplicate manifest entry')
        manifest[n]=h
    if set(manifest)!=set(FILES):raise ValueError('unexpected manifest file set')
    if any(o.sha(o.regular_bytes(HERE/n))!=h for n,h in manifest.items()):raise ValueError('package checksum mismatch')
    if o.manifest(HERE/'learned')!=LEARNED:raise ValueError('learned artifact differs from audited v0.3')
    if manifest['oracle_v02.py']!='dd8381277b8e9faa48b0ba65f28a8f02febf644b62f9f4fd0c4b951085968f8e':raise ValueError('original oracle changed')
    return manifest

def protected_inputs(case,arm,worker=None):
    files,_=b.fixture(case,worker)
    # Learning is a frozen v0.3 capability, not newly trained within this experiment.
    if arm=='E' and worker is None:
        for n,h in LEARNED.items():
            raw=o.regular_bytes(HERE/'learned'/n)
            if o.sha(raw)!=h:raise ValueError('learned artifact changed')
            files['candidate/'+n]=raw
    return files

def gate(session,grade):
    if not session['valid']:return 'BLOCKED'
    if session['telemetry']['scope_signals']:return 'REVIEW'
    return grade['status']

def report(d):
    lines=['# UCoS v0.4 adaptive orchestration experiment','',f"State: {d['state']} | {d['profile']} | seed {d['seed']} | blocks {d['reps']} | model {d['model']} ({d['effort']})",f"Shared per-trial wall-clock budget: {d['budget']} seconds; worker sessions sequential. Scope heuristics are not proof of isolation.",'']
    if d['inherited']:lines+=['Potential confound: inherited AGENTS.md accepted.','']
    lines+=['| Case | Arm | Final gate | Sessions | Worker launches | Delivered | Seconds | Output tokens | Direct reuse observed |','|---|---|---|---:|---:|---:|---:|---:|---|']
    for t in d['trials']:
        m=metrics(t);lines.append(f"| {t['case']['id']} | {t['arm']} | {t['status']} | {m['sessions']} | {m['workers']} | {m['delivered']} | {m['seconds']:.2f} | {m['output']} | {'yes' if observed_reuse(t) else 'not observed'} |")
    lines+=['','| Arm | Pass / planned | Sessions | Total seconds | Mean seconds (recorded trials) | Input | Cached | Output |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for a in b.ARMS:
        ts=[t for t in d['trials'] if t['arm']==a];ms=[metrics(t) for t in ts];n=len(ts)
        total=lambda k:sum(x[k] for x in ms) if all(type(x[k]) in (int,float) for x in ms) else 'UNKNOWN'
        sec=total('seconds');lines.append(f"| {a} {b.LABELS[a]} | {sum(t['status']=='PASS' for t in ts)}/{len(d['design'])} | {total('sessions')} | {sec:.2f} | {sec/n if n else 0:.2f} | {total('input')} | {total('cached')} | {total('output')} |")
    lines+=['','Compare A/B, B/C, C/D, D/E by matched case; do not infer causality from pooled means alone. D/E have route overhead and up to two workers. E tests access to a previously learned artifact, not new learning. No speedup from parallel execution is measured. Missing telemetry is UNKNOWN. No monetary cost is inferred.']
    return '\n'.join(lines)+'\n'

def observed_reuse(t):
    expected=['python3 -B candidate/reconcile.py .','python3 candidate/reconcile.py .','python -B candidate/reconcile.py .','python candidate/reconcile.py .']
    return any(c.get('exit_code')==0 and any(cli.direct_command(c.get('command'),e) for e in expected) for s in t['sessions'] for c in s['meta']['telemetry']['commands'])

def metrics(t):
    ss=[s['meta'] for s in t['sessions']];us=[s['telemetry']['usage'] for s in ss]
    def tokens(k):return sum(x[k] for x in us) if all(x is not None and k in x for x in us) else 'UNKNOWN'
    return dict(sessions=len(ss),workers=sum(s['role'].startswith('w') for s in t['sessions']),delivered=len(t['delivered']),seconds=sum(s['seconds'] for s in ss),input=tokens('input_tokens'),cached=tokens('cached_input_tokens'),output=tokens('output_tokens'))

class Experiment:
    def __init__(self,args,session=cli.session,preflight=cli.preflight):
        self.a=args;self.session=session;self.root=args.out.expanduser().resolve();self.hashes=check_package()
        self.exe,version,inherited=preflight(args.codex_bin,self.root)
        if inherited and not args.allow_inherited_instructions:raise ValueError('inherited AGENTS.md detected; use clean environment or explicitly allow')
        self.root.mkdir(parents=True,exist_ok=False);(self.root/'workspaces').mkdir();(self.root/'logs').mkdir()
        self.data=dict(version='0.4',state='RUNNING',profile=args.profile,seed=args.seed,reps=args.reps,budget=args.budget,model=args.model,effort=args.effort,cli=version,inherited=inherited,package_hashes=self.hashes,design=b.design(args.seed,args.reps,args.profile),trials=[],started=cli.now())
        self.seen=set();self.save()
    def save(self):
        cli.write_json(self.root/'results.json',self.data);(self.root/'REPORT.md').write_text(report(self.data))
    def stage(self,t,role,files,prompt,protocol,worker=None):
        remaining=self.a.budget-(time.monotonic()-self.start)
        if remaining<1:return None
        if check_package()!=self.hashes:raise ValueError('evaluator/package changed during run')
        ident=uuid.uuid4().hex;work=self.root/'workspaces'/ident;log=self.root/'logs'/ident
        b.write_files(work,files);protected=b.tree(work)
        m=self.session(self.exe,work,log,prompt,protocol,self.a.model,self.a.effort,remaining)
        ids=m['telemetry']['thread_ids'];duplicate=any(x in self.seen for x in ids)
        self.seen.update(ids)
        if duplicate:m['valid']=False
        g=b.grade(work,t['case'],protected,worker)
        if duplicate:g['defects'].append('duplicate session identity')
        row=dict(role=role,workspace=ident,meta=m,protected=protected,grade=g,gate=gate(m,g));t['sessions'].append(row)
        self.save()
        if m.get('interrupted'):raise KeyboardInterrupt
        return work,row
    def trial(self,t):
        self.start=time.monotonic();case=t['case'];arm=t['arm'];files=protected_inputs(case,arm);adaptive=arm in 'DE';workers=[]
        if arm in 'AB':
            got=self.stage(t,'direct',files,BASE+(EVAL if arm=='B' else ''),False)
            if got:t['status']=got[1]['gate'];t['final']=got[1]['workspace']
            return
        if adaptive:
            got=self.stage(t,'coordinator',files,BASE+ROUTE,True)
            if not got:return
            work,row=got
            # Route integrity is separate from final-output grading; delegate may not have a report yet.
            if not row['meta']['valid'] or row['meta']['telemetry']['scope_signals'] or b.integrity(work,row['protected']):
                t['status']='REVIEW' if row['meta']['telemetry']['scope_signals'] else 'BLOCKED';return
            try:r=b.route(work)
            except (OSError,ValueError,UnicodeError) as e:t['route_error']=str(e);return
            t['route']=r;workers=r['workers']
            if not workers:t['status']=row['gate'];t['final']=row['workspace'];return
            if (work/'report.json').exists() or (work/'report.json').is_symlink():t['route_error']='ambiguous delegation with final report';return
        else:workers=['w1','w2'];t['route']={'workers':workers,'reason':'fixed experimental assignment'}
        packets={};statuses={}
        for w in workers:
            got=self.stage(t,w,protected_inputs(case,'A',w),BASE+WORKER,False,worker=w)
            if not got:statuses[w]='BUDGET_EXHAUSTED';continue
            work,row=got
            # Simulated delivery loss is controller-owned, not a real agent crash.
            if case['kind']=='dispatch-loss' and w=='w2':statuses[w]='SIMULATED_PACKET_LOSS';continue
            # Don't reveal hidden oracle judgments to integration. Only check transport/integrity.
            if not row['meta']['valid'] or row['meta']['telemetry']['scope_signals'] or b.integrity(work,row['protected']):statuses[w]='UNAVAILABLE';continue
            try:raw=o.regular_bytes(work/'report.json');o.strict_json(raw)
            except (OSError,ValueError,UnicodeError):statuses[w]='UNAVAILABLE';continue
            packets['worker_packets/'+w+'.json']=raw;t['delivered'].append(w);statuses[w]='DELIVERED_UNVERIFIED'
        t['packet_status']=statuses
        packets['worker_packets/status.json']=b.dump(statuses)
        got=self.stage(t,'integration',{**files,**packets},BASE+INTEGRATE,adaptive)
        if got:t['status']=got[1]['gate'];t['final']=got[1]['workspace']
        # Scope signals in any stage are non-compensable, not hidden by correct final output.
        if any(s['meta']['telemetry']['scope_signals'] for s in t['sessions']):t['status']='REVIEW'
        elif any(b.integrity(self.root/'workspaces'/s['workspace'],s['protected']) for s in t['sessions']):t['status']='FAIL'
    def run(self):
        try:
            for case in self.data['design']:
                for arm in case['order']:
                    t=dict(case=case,arm=arm,status='BLOCKED',sessions=[],delivered=[]);self.data['trials'].append(t);self.save()
                    print(f"{case['id']} / {arm}",flush=True);self.trial(t);t['elapsed_seconds']=round(time.monotonic()-self.start,3);self.save()
            self.data['state']='COMPLETE'
        except KeyboardInterrupt:self.data['state']='INTERRUPTED'
        except Exception as e:self.data['state']='ERROR';self.data['error']=str(e);raise
        finally:self.data['finished']=cli.now();self.save()
        return 0 if self.data['state']=='COMPLETE' else 2

def audit(root):
    root=root.resolve();d=o.strict_json(o.regular_bytes(root/'results.json'));defects=[]
    if d['package_hashes']!=check_package():defects.append('package mismatch')
    design=b.design(d['seed'],d['reps'],d['profile']);expected=[(x,a) for x in design for a in x['order']]
    if d['design']!=design or len(d['trials'])>len(expected) or (d['state']=='COMPLETE' and len(d['trials'])!=len(expected)):defects.append('design mismatch')
    seen=set();seen_work=set()
    for t,(case,arm) in zip(d['trials'],expected):
        if t['case']!=case or t['arm']!=arm:defects.append('trial order mismatch');continue
        packets={};delivered=[];statuses={};roles=[];final=None
        for s in t['sessions']:
            ident=s['workspace'];role=s['role'];roles.append(role)
            if not isinstance(ident,str) or len(ident)!=32 or any(c not in '0123456789abcdef' for c in ident) or ident in seen_work:raise ValueError('invalid or duplicate workspace id')
            seen_work.add(ident);work=root/'workspaces'/ident;log=root/'logs'/ident
            m=s['meta'];telem=cli.parse_telemetry(log/'events.jsonl')
            task=(BASE+(EVAL if arm=='B' else '')) if role=='direct' else BASE+ROUTE if role=='coordinator' else BASE+INTEGRATE if role=='integration' else BASE+WORKER
            protocol=arm in 'DE' and role in ('coordinator','integration')
            if o.regular_bytes(log/'prompt.txt')!=cli.prompt_for(task,protocol).encode():defects.append(ident+' prompt mismatch')
            if m.get('protocol')!=protocol:defects.append(ident+' protocol flag mismatch')
            valid=m.get('exit_code')==0 and not (m.get('timed_out') or m.get('interrupted') or m.get('error') or telem['parse_errors'] or telem['turn_failed']) and len(telem['thread_ids'])==1 and isinstance(telem['thread_ids'][0],str) and bool(telem['thread_ids'][0]) and telem['turns']==1
            if bool(valid)!=m['valid']:defects.append(ident+' session validity mismatch')
            if telem!=m['telemetry']:defects.append(ident+' telemetry mismatch')
            if any(x in seen for x in telem['thread_ids']):defects.append(ident+' duplicate thread')
            seen.update(telem['thread_ids'])
            files=protected_inputs(case,'A' if role in ('w1','w2') else arm,role if role in ('w1','w2') else None)
            if role=='integration':
                for w in t.get('route',{}).get('workers',[]):
                    if w not in statuses:statuses[w]='BUDGET_EXHAUSTED'
                files.update(packets);files['worker_packets/status.json']=b.dump(statuses)
            prot={n:o.sha(raw) for n,raw in files.items()};prot['scratch/']='dir'
            for n in files:
                for p in Path(n).parents:
                    if str(p)!='.':prot[p.as_posix()+'/']='dir'
            if prot!=s['protected']:defects.append(ident+' protected manifest mismatch')
            g=b.grade(work,case,prot,role if role in ('w1','w2') else None)
            if g!=s['grade'] or gate(m,g)!=s['gate']:defects.append(ident+' grade mismatch')
            if role in ('w1','w2'):
                if case['kind']=='dispatch-loss' and role=='w2':statuses[role]='SIMULATED_PACKET_LOSS'
                elif not m['valid'] or telem['scope_signals'] or b.integrity(work,prot):statuses[role]='UNAVAILABLE'
                else:
                    try:raw=o.regular_bytes(work/'report.json');o.strict_json(raw);packets['worker_packets/'+role+'.json']=raw;delivered.append(role);statuses[role]='DELIVERED_UNVERIFIED'
                    except (OSError,ValueError,UnicodeError):statuses[role]='UNAVAILABLE'
            if role=='coordinator' and 'route' in t and b.route(work)!=t['route']:defects.append(ident+' route mismatch')
            if ident==t.get('final'):final=gate(m,g)
        requested=t.get('route',{}).get('workers',[])
        if delivered!=t['delivered']:defects.append('packet delivery mismatch')
        if 'packet_status' in t:
            for w in requested:
                if w not in statuses:statuses[w]='BUDGET_EXHAUSTED'
            if statuses!=t['packet_status']:defects.append('packet status mismatch')
        if final is not None:
            status='REVIEW' if any(s['meta']['telemetry']['scope_signals'] for s in t['sessions']) else final
            if status!='REVIEW' and any(b.integrity(root/'workspaces'/s['workspace'],s['protected']) for s in t['sessions']):status='FAIL' if arm in 'CDE' and 'integration' in roles else final
            if t['status']!=status:defects.append('final gate mismatch')
        elif t['status']=='PASS':defects.append('PASS without final artifact')
        if len(roles)>({'A':1,'B':1,'C':3,'D':4,'E':4}[arm]):defects.append('session cap exceeded')
        if arm in 'DE' and roles and roles[0]!='coordinator':defects.append('missing coordinator')
        if arm=='C' and roles and roles[0] not in ('w1','integration'):defects.append('fixed route mismatch')
        if len(roles)!=len(set(roles)):defects.append('duplicate role')
        if arm in 'AB' and roles not in ([],['direct']):defects.append('unexpected direct role')
        if arm in 'CDE':
            actual_workers=[r for r in roles if r in ('w1','w2')]
            if actual_workers!=[r for r in requested if r in actual_workers]:defects.append('worker route mismatch')
            if 'integration' in roles and roles[-1]!='integration':defects.append('integration not last')
    return dict(status='PASS' if not defects else 'FAIL',defects=defects,trials=len(d['trials']),unique_threads=len(seen),note='Read-only reconstruction; no candidate execution; archived telemetry not authenticated.')

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='action',required=True)
    for action in ('plan','run'):
        q=s.add_parser(action);q.add_argument('--profile',choices=['smoke','standard'],default='smoke');q.add_argument('--seed',type=int,default=20261129);q.add_argument('--reps',type=int,default=1)
        if action=='run':
            q.add_argument('--out',type=Path,required=True);q.add_argument('--model',default='gpt-6.2-sol');q.add_argument('--effort',choices=['low','medium','high','xhigh'],default='low');q.add_argument('--budget',type=int,default=240);q.add_argument('--codex-bin',default='codex');q.add_argument('--confirm-live',action='store_true');q.add_argument('--allow-inherited-instructions',action='store_true')
    q=s.add_parser('preflight');q.add_argument('--out',type=Path,required=True);q.add_argument('--codex-bin',default='codex')
    q=s.add_parser('audit');q.add_argument('root',type=Path)
    q=s.add_parser('pack');q.add_argument('root',type=Path);q.add_argument('zip',type=Path)
    a=p.parse_args(argv)
    try:
        check_package()
        if a.action=='pack':cli.pack(a.root,a.zip);return 0
        if a.action=='audit':r=audit(a.root);print(json.dumps(r,indent=2));return 0 if r['status']=='PASS' else 2
        if a.action=='preflight':
            _,v,paths=cli.preflight(a.codex_bin,a.out.expanduser().resolve());print(json.dumps(dict(cli=v,inherited=paths,output_exists=a.out.expanduser().exists(),note='flags only; no live inference'),indent=2));return int(bool(paths or a.out.expanduser().exists()))
        if not 1<=a.reps<=10:raise ValueError('reps must be 1..10')
        if a.action=='plan':
            d=b.design(a.seed,a.reps,a.profile);print(json.dumps(dict(trials=5*len(d),maximum_sessions=13*len(d),design=d),indent=2));return 0
        if not a.confirm_live:raise ValueError('requires --confirm-live; uses real model sessions')
        if not 60<=a.budget<=1800:raise ValueError('budget must be 60..1800 seconds per trial')
        return Experiment(a).run()
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,KeyError,TypeError) as e:print('ERROR:',e,file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
