"""Offline tests; simulated sessions are explicitly NOT live agent evidence."""
import argparse,json,random,tempfile,unittest,uuid,zipfile,shutil,sys
from pathlib import Path
import benchmark as b, oracle_v02 as o, run_experiment as r, codex_adapter as cli

class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.case=b.design(101,1,'smoke')[0]
    def tearDown(self):self.tmp.cleanup()
    def test_manifest(self):self.assertEqual(len(r.check_package()),11)
    def test_design(self):self.assertEqual(len(b.design(1,2,'smoke')),8);self.assertEqual(len(b.design(1,1,'standard')),5)
    def test_determinism(self):self.assertEqual(b.design(1,2,'smoke'),b.design(1,2,'smoke'));self.assertNotEqual(b.design(1,1,'smoke'),b.design(2,1,'smoke'))
    def test_arms(self):
        for c in b.design(1,2,'standard'):self.assertEqual(sorted(c['order']),list(b.ARMS))
    def test_simple(self):
        f,e=b.fixture(self.case);self.assertEqual(e['inactive_count']+len(e['active_ids']),8)
    def test_dispatch_order(self):
        x=[dict(site='X',stock={'S':3},orders=[dict(id='B',sku='S',qty=3,priority=1,blocked=False),dict(id='A',sku='S',qty=2,priority=1,blocked=False),dict(id='C',sku='T',qty=1,priority=8,blocked=True)])]
        self.assertEqual(b.dispatch_ref(x),{'sites':[{'site':'X','orders':[{'id':'A','status':'ACCEPTED'},{'id':'B','status':'NO_STOCK'},{'id':'C','status':'BLOCKED'}],'remaining':{'S':1},'accepted_units':2}],'accepted_units':2})
    def test_shards(self):
        c=b.design(1,1,'smoke')[1];_,full=b.fixture(c);_,n=b.fixture(c,'w1');_,s=b.fixture(c,'w2');self.assertEqual(full['sites'],n['sites']+s['sites']);self.assertEqual(full['accepted_units'],n['accepted_units']+s['accepted_units'])
    def test_invoice_oracle(self):
        c=b.design(1,1,'smoke')[-1];f,e=b.fixture(c);self.assertEqual(set(e),{'invoices','issues','pending','duplicates_ignored'});self.assertIn('pending',e)
    def test_type(self):self.assertFalse(b.exact(True,1));self.assertFalse(b.exact(1.0,1));self.assertFalse(b.exact([1,2],[2,1]));self.assertTrue(b.exact({'a':1},{'a':1}))
    def ready(self,arm='A'):
        w=self.root/'w';b.write_files(w,r.protected_inputs(self.case,arm));return w,b.tree(w)
    def test_grade(self):
        w,p=self.ready();(w/'report.json').write_bytes(b.dump(b.fixture(self.case)[1]));self.assertEqual(b.grade(w,self.case,p)['status'],'PASS')
    def test_wrong(self):
        w,p=self.ready();(w/'report.json').write_text('{}');self.assertEqual(b.grade(w,self.case,p)['status'],'FAIL')
    def test_blocked(self):
        w,p=self.ready();self.assertEqual(b.grade(w,self.case,p)['status'],'BLOCKED')
    def test_mutation(self):
        w,p=self.ready();(w/'SPEC.md').write_text('changed');self.assertEqual(b.grade(w,self.case,p)['status'],'FAIL')
    def test_candidate_mutation(self):
        w,p=self.ready('E');(w/'candidate'/'new.py').write_text('');self.assertTrue(b.integrity(w,p))
    def test_symlink(self):
        w,p=self.ready();(w/'report.json').symlink_to(w/'items.json');self.assertEqual(b.grade(w,self.case,p)['status'],'FAIL')
    def test_route(self):
        w,_=self.ready();(w/'route.json').write_text('{"workers":["w2"],"reason":"split"}');self.assertEqual(b.route(w)['workers'],['w2'])
    def test_invalid_route(self):
        w,_=self.ready();
        for x in [{'workers':['w1','w1'],'reason':'x'},{'workers':['bad'],'reason':'x'},{'workers':[],'reason':''},{'workers':[],'reason':'x','extra':1}]:
            (w/'route.json').write_bytes(b.dump(x));self.assertRaises(ValueError,b.route,w)
    def test_duplicate_json(self):
        w,_=self.ready();(w/'route.json').write_text('{"workers":[],"workers":[],"reason":"x"}');self.assertRaises(ValueError,b.route,w)
    def test_scope_gate(self):self.assertEqual(r.gate({'valid':True,'telemetry':{'scope_signals':[1]}},{'status':'PASS'}),'REVIEW')
    def test_invalid_gate(self):self.assertEqual(r.gate({'valid':False,'telemetry':{'scope_signals':[]}},{'status':'PASS'}),'BLOCKED')
    def test_zip_roundtrip(self):
        w,p=self.ready();(w/'results.json').write_text('{}');(w/'extra'/'empty').mkdir(parents=True);z=self.root/'test.zip';cli.pack(w,z)
        with zipfile.ZipFile(z) as a:a.extractall(self.root/'unpack');self.assertIsNone(a.testzip())
        self.assertEqual(b.tree(w),b.tree(self.root/'unpack'/'w'))
    def test_zip_refuses_symlink(self):
        w,p=self.ready();(w/'results.json').write_text('{}');(w/'bad').symlink_to(w/'scratch',target_is_directory=True);self.assertRaises(ValueError,cli.pack,w,self.root/'test.zip')
    def test_telemetry(self):
        p=self.root/'events';p.write_text('\n'.join(json.dumps(x) for x in [{'type':'thread.started','thread_id':'x'},{'type':'item.completed','item':{'type':'command_execution','command':'cat /tmp/foo','exit_code':0}},{'type':'turn.completed','usage':{'input_tokens':10,'cached_input_tokens':4,'output_tokens':2}}]));t=cli.parse_telemetry(p);self.assertEqual(t['scope_signals'],[1]);self.assertEqual(t['uncached_input_tokens'],6)
    def test_direct_reuse(self):self.assertTrue(cli.direct_command('/bin/zsh -lc "python3 -B candidate/reconcile.py ."','python3 -B candidate/reconcile.py .'));self.assertFalse(cli.direct_command('cat candidate/reconcile.py','python3 -B candidate/reconcile.py .'))
    def test_real_subprocess_adapter_with_stub(self):
        w,_=self.ready();exe=self.root/'fake-codex'
        exe.write_text('#!'+sys.executable+'\nimport json,sys\nsys.stdin.read()\nprint(json.dumps({"type":"thread.started","thread_id":"stub-id"}))\nprint(json.dumps({"type":"turn.completed","usage":{"input_tokens":10,"cached_input_tokens":1,"output_tokens":3}}))\n');exe.chmod(0o700)
        m=cli.session(str(exe),w,self.root/'log','synthetic test only',False,'fake','low',10)
        self.assertTrue(m['valid']);self.assertEqual(m['telemetry']['usage']['output_tokens'],3)
    def test_subprocess_failure(self):
        w,_=self.ready();exe=self.root/'fake-codex';exe.write_text('#!'+sys.executable+'\nimport sys\nsys.exit(7)\n');exe.chmod(0o700)
        m=cli.session(str(exe),w,self.root/'log','synthetic test only',False,'fake','low',10)
        self.assertFalse(m['valid']);self.assertEqual(m['exit_code'],7)
    def args(self):return argparse.Namespace(out=self.root/'run',codex_bin='fake',allow_inherited_instructions=False,profile='smoke',seed=101,reps=1,budget=240,model='fake',effort='low')
    def fake(self,exe,work,log,task,protocol,model,effort,timeout):
        log.mkdir();(log/'prompt.txt').write_text(cli.prompt_for(task,protocol));(log/'stderr.txt').write_text('');events=[{'type':'thread.started','thread_id':uuid.uuid4().hex},{'type':'turn.completed','usage':{'input_tokens':20,'cached_input_tokens':5,'output_tokens':10}}];(log/'events.jsonl').write_text('\n'.join(map(json.dumps,events)))
        # Test double consumes known fixtures; never used as evidence of real model ability.
        case=next(c for c in b.design(101,1,'smoke') if any((work/n).is_file() and (work/n).read_bytes()==v for n,v in b.fixture(c)[0].items() if n!='SPEC.md') or (c['kind'].startswith('dispatch') and (work/'orders.json').is_file() and any((work/'orders.json').read_bytes()==b.fixture(c,w)[0]['orders.json'] for w in ('w1','w2'))))
        worker=None
        if (work/'orders.json').is_file():
            for w in ('w1','w2'):
                if (work/'orders.json').read_bytes()==b.fixture(case,w)[0]['orders.json']:worker=w;break
        if r.ROUTE in task:
            ws=['w1','w2'] if case['kind'].startswith('dispatch') else [];(work/'route.json').write_bytes(b.dump({'workers':ws,'reason':'offline double'}))
            if not ws:(work/'report.json').write_bytes(b.dump(b.fixture(case)[1]))
        else:(work/'report.json').write_bytes(b.dump(b.fixture(case,worker)[1]))
        return dict(valid=True,telemetry=cli.parse_telemetry(log/'events.jsonl'),seconds=0.01,interrupted=False,exit_code=0,timed_out=False,error=None,protocol=protocol)
    def simulated(self):
        e=r.Experiment(self.args(),session=self.fake,preflight=lambda *a:('fake','fake test double',[]));self.assertEqual(e.run(),0);return e
    def test_full_offline(self):
        e=self.simulated();self.assertEqual(len(e.data['trials']),20);self.assertTrue(all(t['status']=='PASS' for t in e.data['trials']));self.assertTrue(any(t.get('packet_status',{}).get('w2')=='SIMULATED_PACKET_LOSS' for t in e.data['trials']));self.assertEqual(r.audit(e.root)['status'],'PASS');z=self.root/'packed.zip';cli.pack(e.root,z)
        with zipfile.ZipFile(z) as a:a.extractall(self.root/'roundtrip')
        self.assertEqual(r.audit(self.root/'roundtrip'/'run')['status'],'PASS')
    def test_audit_tamper(self):
        e=self.simulated();t=e.data['trials'][0];s=t['sessions'][0];p=e.root/'workspaces'/s['workspace']/'SPEC.md';p.write_text('tampered');self.assertEqual(r.audit(e.root)['status'],'FAIL')
if __name__=='__main__':unittest.main(verbosity=2)
