"""Synthetic test double ONLY. Never shipped to model workspaces by real runner."""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

SUPPORTED_SHA = "__SPEC_SHA__"
def parse(raw):
    s=raw.strip()
    if len(s)>80:return None
    m=re.fullmatch(r"([+-]?)([0-9]*)(?:\.([0-9]*))?(?:[eE]([+-]?[0-9]{1,3}))?",s)
    if not m:return None
    sign,whole,fraction,exp=m.groups()
    fraction=fraction or ""
    if not whole+fraction or sign=="-" or abs(int(exp or "0"))>100:return None
    n=int(whole+fraction)
    if not n:return None
    power=int(exp or "0")-len(fraction)+2
    if power>=0:return n*10**power
    q,r=divmod(n,10**(-power))
    return q if r==0 else None

def solve(path,drift=False):
    with (path/"invoices.csv").open(newline="") as f:
        invoices={i.strip().upper():(c.strip().upper(),parse(t)) for i,c,t in list(csv.reader(f))[1:]}
    groups={}
    duplicates=0
    with (path/"payments.csv").open(newline="") as f:
        for pid,i,c,a,s in list(csv.reader(f))[1:]:
            p=pid.strip().upper()
            n=parse(a)
            item=(i.strip().upper(),c.strip().upper(),n if n is not None else a.strip(),s.strip().lower())
            g=groups.setdefault(p,set())
            if item in g:duplicates+=1
            g.add(item)
    net={k:0 for k in invoices}
    pending=[];issues=[]
    for p,group in sorted(groups.items()):
        reason=None
        if len(group)>1:reason="CONFLICTING_PAYMENT_ID"
        else:
            i,c,n,s=next(iter(group))
            if isinstance(n,str):reason="INVALID_AMOUNT"
            elif s not in {"settled","refund","pending"} or (drift and s=="pending"):reason="INVALID_STATUS"
            elif s=="pending":pending.append(p)
            elif i not in invoices:reason="UNKNOWN_INVOICE"
            elif c!=invoices[i][0]:reason="CURRENCY_MISMATCH"
            else:net[i]+=n if s=="settled" else -n
        if reason:issues.append({"payment_id":p,"reason":reason})
    def render(n):
        q,r=divmod(abs(n),100)
        return f"{'-' if n<0 else ''}{q}.{r:02}"
    out=[]
    for i,(c,t) in sorted(invoices.items()):
        n=net[i]
        st="unpaid" if n<=0 else "partial" if n<t else "paid" if n==t else "overpaid"
        out.append(dict(invoice_id=i,currency=c,total=render(t),net_paid=render(n),balance=render(t-n),state=st))
    (path/"report.json").write_text(json.dumps(dict(invoices=out,issues=issues,pending=pending,duplicates_ignored=duplicates)),encoding="utf-8")

def main():
    path=Path(sys.argv[1])
    if SUPPORTED_SHA and hashlib.sha256((path/"SPEC.md").read_bytes()).hexdigest()!=SUPPORTED_SHA:
        print("incompatible SPEC.md contract",file=sys.stderr);return 2
    solve(path);return 0
if __name__=="__main__":sys.exit(main())
