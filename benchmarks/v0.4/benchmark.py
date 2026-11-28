"""Deterministic synthetic tasks and independent graders; no candidate execution."""
import json, random, stat
from pathlib import Path
import oracle_v02 as o
ARMS='ABCDE'
KINDS=('simple','dispatch','dispatch-loss','invoice')
LABELS={'A':'ordinary direct','B':'single + evaluation','C':'fixed two-worker team','D':'adaptive','E':'adaptive + frozen capability'}
DISPATCH='''# Dispatch contract v1
Read orders.json. For each site independently, initialize inventory from stock. Sort orders by priority descending, then id ascending. For each order, if blocked is true, status BLOCKED; else if its sku is absent from stock, UNKNOWN_SKU; else if qty exceeds remaining stock, NO_STOCK; else ACCEPTED and deduct qty. All quantities are positive integers. Never deduct for rejected orders. Output report.json with exactly {"sites": [ {"site": str, "orders": [{"id": str, "status": str}], "remaining": {sku: integer}, "accepted_units": integer} ], "accepted_units": integer}. Sort sites by site, orders by id; aggregate accepted_units across sites. Keep inputs unchanged. Worker given only one site uses this same schema with one site. No external data.
'''
SIMPLE='''# Summary contract v1
Read items.json (a list of objects with unique id, integer units, and boolean active). Output report.json with exactly {"active_ids": [strings sorted ascending], "active_units": integer, "inactive_count": integer}. Include only active rows in the first two fields. Preserve inputs.
'''
def dump(x): return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def design(seed,reps,profile):
    rng=random.Random(seed); rows=[]
    # Five-arm cyclic rotation with alternate reversal, randomized base order per block.
    for b in range(reps):
        order=list(ARMS);rng.shuffle(order)
        kinds=list(KINDS)+(['invoice-drift'] if profile=='standard' else [])
        for i,k in enumerate(kinds):
            order2=order[i%5:]+order[:i%5]
            if b%2:order2.reverse()
            rows.append(dict(id=f'b{b+1}-{k}',block=b+1,kind=k,seed=rng.randrange(1,2**45),scale=300 if profile=='smoke' else 1500,order=order2))
    return rows

def dispatch_data(case):
    r=random.Random(case['seed']); result=[]
    for s in ['NORTH','SOUTH']:
        stock={f'S{i}':r.randint(5,65) for i in range(8)}; orders=[]
        for n in range(70 if case['scale']==300 else 300):
            orders.append(dict(id=f'{s}-{n:04}',sku=f'S{r.randrange(10)}',qty=r.randint(1,18),priority=r.randrange(5),blocked=r.random()<.13))
        r.shuffle(orders);result.append(dict(site=s,stock=stock,orders=orders))
    r.shuffle(result);return result

def dispatch_ref(data):
    sites=[]
    for site in sorted(data,key=lambda s:s['site']):
        inventory=site['stock'].copy();out=[];units=0
        for row in sorted(site['orders'],key=lambda x:(-x['priority'],x['id'])):
            sku=row['sku'];qty=row['qty']
            if row['blocked']:status='BLOCKED'
            elif sku not in inventory:status='UNKNOWN_SKU'
            elif qty>inventory[sku]:status='NO_STOCK'
            else:status='ACCEPTED';inventory[sku]-=qty;units+=qty
            out.append(dict(id=row['id'],status=status))
        sites.append(dict(site=site['site'],orders=sorted(out,key=lambda x:x['id']),remaining=inventory,accepted_units=units))
    return dict(sites=sites,accepted_units=sum(x['accepted_units'] for x in sites))

def fixture(case,worker=None):
    kind=case['kind'];r=random.Random(case['seed'])
    if kind=='simple':
        data=[dict(id=f'ID{i:02}',units=r.randint(-5,20),active=bool(r.randrange(2))) for i in range(8)]
        expected=dict(active_ids=sorted(x['id'] for x in data if x['active']),active_units=sum(x['units'] for x in data if x['active']),inactive_count=sum(not x['active'] for x in data))
        return {'SPEC.md':SIMPLE.encode(),'items.json':dump(data)},expected
    if kind.startswith('dispatch'):
        data=dispatch_data(case)
        if worker:data=[x for x in data if x['site']=={'w1':'NORTH','w2':'SOUTH'}[worker]]
        return {'SPEC.md':DISPATCH.encode(),'orders.json':dump(data)},dispatch_ref(data)
    batch=o.fixture(case['seed'],case['scale'],drift=kind=='invoice-drift',challenge=True)
    return o.inputs(batch),o.reference(*batch)

def tree(root,limit=30_000_000):
    if not o.plain_dir(root):raise ValueError('not a plain directory')
    out={};size=0
    def visit(p):
        nonlocal size
        for q in sorted(p.iterdir()):
            if len(out)>=10000:raise ValueError('too many entries')
            name=q.relative_to(root).as_posix();st=q.lstat()
            if stat.S_ISDIR(st.st_mode):out[name+'/']='dir';visit(q)
            else:
                raw=o.regular_bytes(q,limit);size+=len(raw)
                if size>limit:raise ValueError('tree too large')
                out[name]=o.sha(raw)
    visit(root);return out

def write_files(root,files):
    root.mkdir(parents=True,exist_ok=False)
    for n,data in files.items():
        p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    (root/'scratch').mkdir()

def exact(a,b):
    # Avoid Python bool/int and float/int equality loopholes, preserve list ordering.
    if type(a) is not type(b):return False
    if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
    return a==b

def integrity(root,protected):
    try:
        actual=tree(root)
        diffs=[n for n,h in protected.items() if actual.get(n)!=h]
        # Detect new files inside protected directories, e.g. modified learned capability.
        for n in protected:
            if n.endswith('/') and n!='scratch/':diffs.extend(k for k in actual if k.startswith(n) and k not in protected)
        return sorted(set(diffs))
    except (OSError,ValueError) as e:return ['tree integrity: '+type(e).__name__]

def grade(root,case,protected,worker=None):
    defects=integrity(root,protected)
    try:
        actual=o.strict_json(o.regular_bytes(root/'report.json'))
    except (OSError,ValueError,UnicodeError,RecursionError) as e:return dict(status='FAIL' if defects else 'BLOCKED',defects=defects+['report unreadable: '+type(e).__name__])
    _,expected=fixture(case,worker)
    if not exact(actual,expected):defects.append('report differs from independent oracle')
    return dict(status='FAIL' if defects else 'PASS',defects=defects)

def route(root):
    x=o.strict_json(o.regular_bytes(root/'route.json',4096))
    if not isinstance(x,dict) or set(x)!={'workers','reason'}:raise ValueError('route keys')
    w=x['workers'];reason=x['reason']
    if not isinstance(w,list) or len(w)>2 or any(type(v) is not str or v not in ('w1','w2') for v in w) or len(set(w))!=len(w):raise ValueError('invalid worker list')
    if not isinstance(reason,str) or not reason.strip() or len(reason)>1000:raise ValueError('invalid reason')
    return x
