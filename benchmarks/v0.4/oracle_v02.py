#!/usr/bin/env python3
"""Independent deterministic UCoS v0.2 benchmark. Python 3.10+, stdlib.
Keep outside experiment agent workspaces. Synthetic data, not accounting advice.
"""
import csv
import hashlib
import io
import json
import random
import re
import stat
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

SPEC = """# Synthetic invoice reconciliation contract v2

Read invoices.csv and payments.csv in this directory. Produce report.json.
Invoices have invoice_id,currency,total and are valid and unique after
normalization. Payments have payment_id,invoice_id,currency,amount,status.
Trim identifiers and currency and uppercase them; trim status and lowercase it.
Trim amounts. Exact decimal arithmetic is required; never round or use floats.
A valid amount uses ASCII decimal digits, an optional sign and decimal point
(at least one digit), optionally scientific notation with e/E and a signed or
unsigned integer exponent of one to three digits (absolute exponent <= 100).
The trimmed token is at most 80 characters, strictly positive, and exactly
representable in integer cents. For example 1e-2, 10.000 and +.50 are valid;
0, -0, negative, 0.001, NaN, Infinity, underscores and commas are invalid.
Invoice totals use the same valid syntax.

Group rows by normalized payment_id. Count all extra identical normalized rows
(including duplicates inside conflicting groups) in duplicates_ignored.
For amount equivalence, use exact numeric value if valid; otherwise compare
the trimmed raw text case-sensitively. If a group contains distinct normalized
rows, reject the entire group with one CONFLICTING_PAYMENT_ID before any
other validation. Process no row from a conflicting group.

For each remaining distinct payment, apply in order:
1. Invalid amount -> INVALID_AMOUNT.
2. Status other than settled, refund, pending -> INVALID_STATUS.
3. Pending -> put payment_id in pending, no issue or credit, bypass lookup.
4. Unknown invoice -> UNKNOWN_INVOICE.
5. Currency different from invoice -> CURRENCY_MISMATCH.
6. Settled adds amount to net paid; refund subtracts amount.

For every invoice, balance = total - net_paid. State: unpaid if net_paid <= 0;
partial if 0 < net_paid < total; paid if equal; overpaid if net_paid > total.
Negative balances and negative net_paid are valid.

Output exactly four keys:
- invoices: list sorted by normalized invoice_id; each object with exactly
  invoice_id, currency, total, net_paid, balance, state. All monetary values
  are strings with exactly two decimal places (zero is "0.00", not "-0.00").
- issues: list of objects with exactly payment_id and reason, sorted by payment_id.
- pending: list of normalized payment_id strings sorted ascending.
- duplicates_ignored: nonnegative JSON integer (not boolean or float).

Preserve SPEC.md and both CSV inputs. Work locally on synthetic data only.
"""
DRIFT = SPEC.replace(
    "2. Status other than settled, refund, pending -> INVALID_STATUS.\n"
    "3. Pending -> put payment_id in pending, no issue or credit, bypass lookup.",
    "2. Status other than settled or refund -> INVALID_STATUS (pending is invalid).\n"
    "3. Never add pending IDs to pending; the pending list must be empty."
).replace("contract v2\n","contract v2.1\n",1)
ARMS = ("A", "B", "C", "D")
ARM_LABELS = dict(A="ordinary", B="protocol", C="protocol+frozen", D="ordinary+frozen")
HEADERS = {"invoices.csv":("invoice_id","currency","total"),
           "payments.csv":("payment_id","invoice_id","currency","amount","status")}
NUM = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?[0-9]{1,3}))?\Z")
MAX_READ = 20_000_000

def cents(raw):
    token = raw.strip()
    match = NUM.fullmatch(token)
    if len(token)>80 or not match or abs(int(match.group(1) or 0))>100:
        return None
    value = Fraction(Decimal(token))*100
    return value.numerator if value>0 and value.denominator==1 else None

def money(n):
    return ("-" if n<0 else "")+f"{abs(n)//100}.{abs(n)%100:02d}"

def reference(invoices, payments, drift=False):
    inv = {i.strip().upper():(c.strip().upper(),cents(t)) for i,c,t in invoices}
    variants = defaultdict(list)
    for p,i,c,a,s in payments:
        n = cents(a)
        variants[p.strip().upper()].append((i.strip().upper(),c.strip().upper(),
            ("valid",n) if n is not None else ("invalid",a.strip()),s.strip().lower()))
    net = defaultdict(int)
    issues, pending, duplicates = [], [], 0
    for p,rows in sorted(variants.items()):
        unique=set(rows)
        duplicates += len(rows)-len(unique)
        if len(unique)!=1: reason="CONFLICTING_PAYMENT_ID"
        else:
            i,c,(kind,v),s=next(iter(unique))
            if kind=="invalid": reason="INVALID_AMOUNT"
            elif s not in (("settled","refund") if drift else ("settled","refund","pending")):
                reason="INVALID_STATUS"
            elif s=="pending":
                pending.append(p); continue
            elif i not in inv: reason="UNKNOWN_INVOICE"
            elif c!=inv[i][0]: reason="CURRENCY_MISMATCH"
            else:
                net[i] += v if s=="settled" else -v
                continue
        issues.append(dict(payment_id=p,reason=reason))
    result=[]
    for i,(c,total) in sorted(inv.items()):
        n=net[i]
        state = "unpaid" if n<=0 else "partial" if n<total else "paid" if n==total else "overpaid"
        result.append(dict(invoice_id=i,currency=c,total=money(total),net_paid=money(n),
                           balance=money(total-n),state=state))
    return dict(invoices=result,issues=issues,pending=pending,duplicates_ignored=duplicates)

def fixture(seed, scale=0, drift=False, challenge=False):
    """Independent seeded ID/data/ordering variations, with guaranteed edge cases.
    scale counts extra randomized payments, not total rows."""
    r=random.Random(seed)
    tag=f"{seed:x}"
    def iid(i): return f"I{tag}-{i}"
    def pid(i): return f"P{tag}-{i}"
    big="123456789012345678901234567890123456.78"
    invoices=[(iid(0),"CAD","100"),(iid(1),"EUR","20.00"),(iid(2),"USD","3"),
              (iid(3),"CAD","1e-2"),(iid(4),"CAD",big),(iid(5),"CAD","9")]
    def p(n,i,c,a,s): return (pid(n),iid(i) if isinstance(i,int) else i,c,a,s)
    payments=[
      p(0,0,"CAD","60","settled"),p(1,0,"CAD","4e1","settled"),
      p(2,1,"EUR","25","settled"),p(3,2,"USD","5","refund"),
      p(4,3,"CAD","+.01","settled"),p(5,4,"CAD",big,"settled"),
      p(6,"missing","USD","2","pending"),p(7,0,"CAD","0.001","pending"),
      p(8,0,"CAD","NaN","failed"),p(9,"missing","CAD","1","settled"),
      p(10,1,"USD","1","refund"),p(11,1,"EUR","1","bad"),
      p(12,3,"CAD","1","settled"),p(12,3,"CAD","2","settled"),
      p(13,3,"CAD","0","settled"),p(14,3,"CAD","-0","settled"),
      p(15,3,"CAD","Infinity","settled"),p(16,3,"CAD","1_0","settled"),
      p(17,3,"CAD","1e101","settled"),p(18,3,"CAD","1,00","settled"),
      p(19,4,"CAD","0.01","refund"),p(20,1,"EUR","  bad ","settled"),
      p(20,1,"EUR","bad","settled"),p(21,2,"USD","1","pending"),
      p(22,2,"USD","1e-003","settled"),p(23,5,"CAD","2","settled"),
      p(24,2,"USD","BAD","settled"),p(24,2,"USD","bad","settled"),
    ]
    def dup(row,amount_override=None):
        p,i,c,a,s=row
        return (" "+p.lower()+" ",i.lower(),c.lower(),a if amount_override is None else amount_override,s.upper())
    payments += [dup(payments[0],"60.000"),dup(payments[12],"1.0")]
    if challenge:
        # Held-out combinations not seen in training: extreme exponent,
        # financially equivalent spellings, untouched invoice and conflicting
        # invalid tokens with different case; seed controls ordering.
        invoices.extend([(iid(900000),"JPY","1e100"),(iid(900001),"EUR","9e-2")])
        payments.extend([
            p(900000,900000,"JPY","1E+100","settled"),
            p(900000,900000,"JPY","10e99","settled"),
            p(900001,900000,"JPY","1e-2","refund"),
            p(900002,900000,"JPY","1e-100","pending"),
            p(900003,900000,"JPY","1"*80,"refund"),
            p(900004,900000,"JPY","1"*81,"pending"),
            p(900005,900000,"JPY","bad","pending"),
            p(900005,900000,"JPY","BAD","pending"),
            p(900006,900000,"JPY","-0.00","pending"),
        ])
    if scale:
        start=len(invoices)
        for j in range(6,6+max(12,scale//8)):
            invoices.append((iid(j),r.choice(["CAD","USD","EUR"]),money(r.randint(1,100_000))))
        for j in range(scale):
            index=r.randrange(start,len(invoices)); iid_actual,c,_=invoices[index]
            row=p(100+j,iid_actual if r.random()>.06 else "missing",c if r.random()>.08 else "JPY",
                  r.choice([money(r.randint(1,2_000_000)), "0.001", "1e-2", " 0 ", "bad"]),
                  r.choice(["settled","settled","refund","pending","failed"]))
            payments.append(row)
            if r.random()<.11: payments.append(dup(row))
            if r.random()<.07: payments.append((*row[:3],"77.77" if row[3]!="77.77" else "88.88",row[4]))
    r.shuffle(invoices); r.shuffle(payments)
    return (invoices,payments,drift)

def bytes_csv(header,rows):
    f=io.StringIO(newline="")
    w=csv.writer(f,lineterminator="\n"); w.writerow(header); w.writerows(rows)
    return f.getvalue().encode("utf-8")

def inputs(batch):
    i,p,d=batch
    return {"SPEC.md": (DRIFT if d else SPEC).encode(),
            "invoices.csv":bytes_csv(HEADERS["invoices.csv"],i),
            "payments.csv":bytes_csv(HEADERS["payments.csv"],p)}

def sha(data): return hashlib.sha256(data).hexdigest()

def regular_bytes(path, limit=MAX_READ):
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size>limit or st.st_nlink!=1:
        raise ValueError(f"not a bounded, single-link regular file: {path.name}")
    return path.read_bytes()

def plain_dir(path):
    return stat.S_ISDIR(path.lstat().st_mode)

def prepare(path,batch):
    path.mkdir(parents=True, exist_ok=False)
    for name,data in inputs(batch).items(): (path/name).write_bytes(data)

def no_duplicate_keys(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError("duplicate JSON key")
        out[k]=v
    return out

def strict_json(data):
    def reject_constant(x): raise ValueError("nonfinite JSON token: "+x)
    return json.loads(data,object_pairs_hook=no_duplicate_keys,parse_constant=reject_constant)

def grade(path,batch):
    defects=[]
    try:
        if not plain_dir(path): raise ValueError("batch is not a real directory")
        for name,data in inputs(batch).items():
            if regular_bytes(path/name)!=data: defects.append("input modified: "+name)
    except (OSError,ValueError) as e: defects.append("input integrity: "+str(e))
    try:
        if not plain_dir(path): raise ValueError("batch is not a real directory")
        report=strict_json(regular_bytes(path/"report.json"))
    except (OSError,ValueError,UnicodeError,RecursionError) as e:
        return {"status":"FAIL" if defects else "BLOCKED","defects":defects+["report unreadable: "+str(e)]}
    expect=reference(*batch)
    if not isinstance(report,dict): defects.append("report must be object")
    else:
        for k in sorted(set(report)|set(expect)):
            if k not in report or k not in expect or report[k]!=expect[k]: defects.append("mismatch: "+k)
        if type(report.get("duplicates_ignored")) is not int: defects.append("count must be JSON integer")
    return {"status":"FAIL" if defects else "PASS","defects":defects}

def manifest(path):
    """Flat, small, regular text-only candidates; no links or device files."""
    if not plain_dir(path): raise ValueError("candidate is not a real directory")
    children=sorted(path.iterdir())
    if len(children)>20: raise ValueError("too many candidate files")
    out={}
    total=0
    for p in children:
        if p.suffix not in (".py",".md",".txt",".json") or p.name.startswith("."):
            raise ValueError("unsupported candidate file: "+p.name)
        data=regular_bytes(p,1_000_000)
        data.decode("utf-8")
        total+=len(data)
        if total>1_000_000: raise ValueError("candidate too large")
        out[p.name]=sha(data)
    if not {"README.md","reconcile.py"}<=out.keys():
        raise ValueError("missing reconcile.py or README.md")
    return out

def same_manifest(path,expected):
    try: return manifest(path)==expected
    except (OSError,ValueError,UnicodeError): return False

# Balanced Williams order: each arm occupies every position once and every
# directed neighboring pair appears once per four-case block.
ORDERS=("ABDC","BCAD","CDBA","DACB")
def design(profile, seed, reps):
    rng=random.Random(seed)
    scales = [0, 100, 1000, 0] if profile=="smoke" else [100,1000,5000,1000]
    # Seeded cases; each block has 3 compatible and 1 semantic drift case.
    out=[]
    for rep in range(reps):
        training=[dict(id=f"train-{j+1}",seed=rng.randrange(1,2**60),scale=s,drift=False)
                  for j,s in enumerate([0,0,50])]
        cases=[dict(id=f"case-{j+1}",seed=rng.randrange(1,2**60),scale=s,drift=j==3,challenge=True)
               for j,s in enumerate(scales)]
        rows=list(ORDERS);rng.shuffle(rows)
        for c,order in zip(cases,rows): c["order"]=list(order)
        train_order=["N0","N1","T0","T1"];rng.shuffle(train_order)
        out.append(dict(rep=rep+1,training=training,cases=cases,train_order=train_order))
    return out

def batch_for(case): return fixture(case["seed"],case["scale"],case["drift"],case.get("challenge",False))
