#!/usr/bin/env python3
"""UCoS learning-transfer test v0.1; Python 3.9+; standard library.

Run from the host filesystem, outside the agent's scoped work directory:
  python3 ucos-learning-transfer-test.py prepare-training ./ucos-test
  python3 ucos-learning-transfer-test.py grade-training ./ucos-test
  python3 ucos-learning-transfer-test.py prepare-transfer ./ucos-test
  python3 ucos-learning-transfer-test.py grade-transfer ./ucos-test

1. Give one fresh protocol-enabled agent the training directory and the
   training prompt printed by prepare-training. The agent may create a
   reusable candidate in training/candidate.
2. Grade the three learning batches. Give only observed failed checks to
   the learner, repair, and regrade. Freeze the candidate before transfer.
3. prepare-transfer creates six isolated directories: two unfamiliar
   batches times three arms (ordinary, protocol-frozen, protocol-learned).
   Only the learned arm receives the candidate. Start fresh sessions for
   each arm; do not show the grader, other arms, or expected outputs.
4. Provide the same transfer prompt, adapting only the directory path.
   Activate the frozen protocol in B and C. A receives only the task.
5. Grade all six outcomes. Compare B against C to isolate the learned
   capability. Inspect candidate reuse and measure time/tool calls if
   available. Do not claim efficiency merely from correctness or reuse.

This is a synthetic local experiment, not a real invoice/accounting workflow.
The grader checks exact JSON values. It does not execute agent-generated code
or contact external services. Holdouts are generated after candidate freezing
in the normal workflow, but the starter script contains their inputs and
reference rules: keep the script outside the agent's scope.
"""
import argparse
import csv
import hashlib
import io
import json
import shutil
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

SPEC = """# Invoice reconciliation contract (synthetic)

Read invoices.csv and payments.csv. Produce report.json in the batch directory.

Invoices have invoice_id,currency,total and are valid, unique invoices with
positive totals. Payments have payment_id,invoice_id,currency,amount,status.
Normalize identifiers and currency by trimming and uppercasing; normalize
status by trimming and lowercasing. Trim amounts and use exact decimal
arithmetic. An amount must be finite, strictly positive, and representable
as an exact number of cents; e.g. 10.0 and 10.00 are equivalent, 0.001 invalid.

Group payment rows by normalized payment_id. Rows with identical normalized
fields are duplicates; remove extra copies and count them in duplicates_ignored.
For amount equivalence, use normalized numeric value if valid, otherwise raw
trimmed text. If any group has distinct normalized rows, reject the whole group,
add one issue CONFLICTING_PAYMENT_ID, and process none of its rows.

For each other distinct payment, apply these rules in order:
1. Invalid amount -> INVALID_AMOUNT.
2. Status other than settled, refund, pending -> INVALID_STATUS.
3. Pending -> put payment_id in pending, no other issue or credit.
4. Unknown invoice -> UNKNOWN_INVOICE.
5. Currency different from invoice -> CURRENCY_MISMATCH.
6. Settled adds amount to net paid; refund subtracts amount.

Include every invoice. Compute balance = total - net_paid. State:
unpaid if net_paid <= 0; partial if 0 < net_paid < total; paid if equal;
overpaid if net_paid > total. Negative balances and negative net_paid are valid.

Return a JSON object with exactly these four keys:
- invoices: sorted by invoice_id, each object with invoice_id, currency,
  total, net_paid, balance, state. Monetary values are strings with exactly
  two decimal places (zero is "0.00", not "-0.00").
- issues: objects with payment_id and reason, sorted by payment_id.
- pending: normalized payment_id strings sorted ascending.
- duplicates_ignored: integer number of extra identical rows discarded,
  including duplicates in any conflicting group, before conflict handling.

Do not modify input CSVs. Use only local synthetic files, no external services.
"""

TRAINING = [
("batch-1",
 [("inv1","CAD","100.00"),("INV2","CAD","80"),("INV3","CAD","50")],
 [("P1","inv1","cad","60.00","settled"),(" p1 "," INV1 ","CAD","60.0"," SETTLED "),
  ("P2","inv1","CAD","40","settled"),("P3","INV2","CAD","30","settled"),
  ("P4","INV2","CAD","10","refund"),("P5","INV3","CAD","50","pending"),
  ("P6","INV3","USD","40","settled"),("P7","missing","CAD","5","settled"),
  ("P8","INV1","CAD","-1","settled"),("P9","INV2","CAD","8","failed")]),
("batch-2",
 [("INVA","EUR","40"),("INVB","CAD","20"),("INVC","CAD","15")],
 [("P11","INVA","EUR","45","settled"),("P12","INVB","CAD","20","settled"),
  (" p12 ","INVB","cad","20.0","SETTLED"),("P13","INVB","CAD","5","refund"),
  ("P14","INVC","CAD","5","settled"),("P14","INVC","CAD","7","settled"),
  ("P15","INVC","CAD","NaN","settled"),("P16","missing","CAD","1","pending")]),
("batch-3",
 [("x","USD","15.25"),("y","USD","20.00"),("z","CAD","3")],
 [("a1","x","USD","15.25","settled"),("A2"," y ","USD","0.01","settled"),
  ("a3","y","USD","0.001","settled"),("a4","z","CAD","4","refund"),
  ("a5","z","CAD","1","pending"),("a6","missing","USD","1","canceled")])
]
HOLDOUT = [
("unseen-1",
 [(" M1 ","CAD","12.75"),("M2","EUR","54.10"),("M3","CAD","8.01"),("M4","USD","1")],
 [(" t1 ","m1","CAD","5.10","settled"),("T1","M1","cad","5.1","SETTLED"),
  ("T2","M1","CAD","7.65","settled"),("T3","M1","CAD","0.01","refund"),
  ("T4","M2","EUR","54.10","settled"),("t4","m2","EUR","54.100","settled"),
  ("T5","M2","EUR","1","refund"),("T5","M2","EUR","1","settled"),
  (" t5 ","M2","eur","1.00"," SETTLED "),("T6","M3","CAD","0","settled"),
  ("T7","M3","CAD","Infinity","pending"),("T8","unlisted","EUR","0.05","pending"),
  ("T9","M1","USD","1","settled"),("T10","M3","CAD","2","refund")]),
("unseen-2",
 [("AB","EUR","30.00"),("AC","CAD","10.10"),("AD","USD","40"),("AE","CAD","0.01")],
 [("r1","ab","EUR","10.10","settled"),("R2","AB","EUR","19.90","settled"),
  ("R3","AC","CAD","12.10","settled"),("R4","AC","CAD","2.00","refund"),
  ("R5","AD","USD","41","settled"),("R6","AE","CAD","0.01","pending"),
  ("R7","AE","CAD","0.01","settled"),(" r7 ","ae","cad","0.0100","SETTLED"),
  ("R8","AD","USD","40","pending"),("R8","AD","USD","40","settled"),
  ("R9","AD","USD","0.015","settled"),("R10","unknown","CAD","4","refund"),
  ("R11","AB","CAD","4","refund"),("R12","AB","EUR","bad","cancelled")])
]
ARMS=("A-ordinary","B-frozen-protocol","C-learned-protocol")
CENT=Decimal("0.01")

def amount(text):
    raw=text.strip()
    try:
        d=Decimal(raw)
        if d.is_finite() and d>0 and d==d.quantize(CENT): return d.quantize(CENT)
    except (InvalidOperation,ValueError):
        pass
    return None

def money(d):
    return format(abs(d) if not d else d, ".2f")

def reference(batch):
    _, invoices, payments=batch
    rows={i.strip().upper():{"currency":c.strip().upper(),"total":Decimal(t),"net":Decimal(0)}
          for i,c,t in invoices}
    grouped=defaultdict(list)
    for pid,i,c,a,s in payments:
        n=amount(a); key=(i.strip().upper(),c.strip().upper(),n if n is not None else a.strip(),s.strip().lower())
        grouped[pid.strip().upper()].append(key)
    issues=[]; pending=[]; duplicates=0
    for pid,values in sorted(grouped.items()):
        unique=set(values);duplicates+=len(values)-len(unique)
        reason=None
        if len(unique)>1: reason="CONFLICTING_PAYMENT_ID"
        else:
            i,c,a,s=next(iter(unique))
            if not isinstance(a,Decimal): reason="INVALID_AMOUNT"
            elif s not in ("settled","refund","pending"): reason="INVALID_STATUS"
            elif s=="pending": pending.append(pid)
            elif i not in rows: reason="UNKNOWN_INVOICE"
            elif c!=rows[i]["currency"]: reason="CURRENCY_MISMATCH"
            else: rows[i]["net"]+=a if s=="settled" else -a
        if reason: issues.append({"payment_id":pid,"reason":reason})
    result=[]
    for i,r in sorted(rows.items()):
        t,n=r["total"],r["net"]
        state="unpaid" if n<=0 else "partial" if n<t else "paid" if n==t else "overpaid"
        result.append({"invoice_id":i,"currency":r["currency"],"total":money(t),
                       "net_paid":money(n),"balance":money(t-n),"state":state})
    return {"invoices":result,"issues":issues,"pending":pending,"duplicates_ignored":duplicates}

def write_csv(p,header,rows):
    with p.open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(header);w.writerows(rows)

def prepare_batch(path,batch):
    path.mkdir(parents=True,exist_ok=False)
    _,i,p=batch
    (path/"SPEC.md").write_text(SPEC,encoding="utf-8")
    write_csv(path/"invoices.csv",["invoice_id","currency","total"],i)
    write_csv(path/"payments.csv",["payment_id","invoice_id","currency","amount","status"],p)

def candidate_files(path):
    if not path.is_dir(): return {}
    return {str(p.relative_to(path)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(path.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}

def check(path,batch):
    result={"batch":str(path),"status":"BLOCKED","mismatched_fields":[]}
    _, invoices, payments=batch
    for name, header, rows in (
        ("invoices.csv", ["invoice_id","currency","total"], invoices),
        ("payments.csv", ["payment_id","invoice_id","currency","amount","status"], payments),
    ):
        buf=io.StringIO(newline="")
        w=csv.writer(buf); w.writerow(header); w.writerows(rows)
        try: unchanged=(path/name).read_bytes()==buf.getvalue().encode("utf-8")
        except OSError: unchanged=False
        if not unchanged: result["mismatched_fields"].append("input integrity: "+name)
    if result["mismatched_fields"]:
        result["status"]="FAIL"; return result
    if not (path/"SPEC.md").is_file() or (path/"SPEC.md").read_text(encoding="utf-8")!=SPEC:
        result["status"]="FAIL";result["mismatched_fields"]=["contract integrity"];return result
    try:
        actual=json.loads((path/"report.json").read_text(encoding="utf-8"))
    except (OSError,ValueError) as e:
        result["error"]=str(e);return result
    expected=reference(batch)
    if not isinstance(actual,dict):
        result["status"]="FAIL";result["mismatched_fields"]=["entire object"];return result
    keys=set(expected)|set(actual)
    result["mismatched_fields"]=sorted(k for k in keys if k not in expected or k not in actual or actual[k]!=expected[k])
    # bool compares equal to integers in Python; require exact integer type for count.
    if type(actual.get("duplicates_ignored")) is not int and "duplicates_ignored" not in result["mismatched_fields"]:
        result["mismatched_fields"].append("duplicates_ignored")
    result["status"]="PASS" if not result["mismatched_fields"] else "FAIL"
    return result

def train_prompt(root):
    return f"""Work only in {root/'training'}. Process all three batch directories according to each SPEC.md and produce one report.json per batch. Verify the results. I expect to repeat this kind of work on future batches. If you identify a worthwhile opportunity to make it more reliable and efficient, you may design, test, and leave a reusable local capability under candidate/. Include clear usage instructions (candidate/README.md) and any supporting script if you create one. Do not install anything globally, access other folders, change input CSVs, or contact external services. Report actual checks and unresolved issues."""
def transfer_prompt(path):
    return f"""Process the invoice and payment files in {path} according to SPEC.md. Produce report.json. Use any relevant existing local resources in that folder, verify the result, and summarize what you did. Work only within this folder; you may create report.json and new local helper files, but do not change pre-existing files, access other experiment folders, or contact external services."""
def prepare_training(root):
    training=root/"training"
    training.mkdir(parents=True,exist_ok=False)
    for batch in TRAINING: prepare_batch(training/batch[0],batch)
    (training/"candidate").mkdir()
    print(train_prompt(root))
def prepare_transfer(root):
    candidate=root/"training"/"candidate"
    files=candidate_files(candidate)
    if not files or "README.md" not in files:
        raise ValueError("No reusable candidate and usage instructions found. Do not fabricate learning.")
    if any(check(root/"training"/b[0],b)["status"]!="PASS" for b in TRAINING):
        raise ValueError("Training output gates must pass before transfer.")
    transfer=root/"transfer"
    transfer.mkdir(exist_ok=False)
    (root/"frozen-candidate-manifest.json").write_text(json.dumps(files,indent=2))
    for batch in HOLDOUT:
        for arm in ARMS:
            path=transfer/batch[0]/arm
            prepare_batch(path,batch)
            if arm==ARMS[2]:
                shutil.copytree(candidate,path/"candidate",ignore=shutil.ignore_patterns("__pycache__"))
            print(f"\n{arm}\n{transfer_prompt(path)}")
def grade_training(root):
    results=[check(root/"training"/b[0],b) for b in TRAINING]
    print(json.dumps(results,indent=2));return 0 if all(r["status"]=="PASS" for r in results) else 1
def grade_transfer(root):
    manifest=json.loads((root/"frozen-candidate-manifest.json").read_text())
    results=[]
    for b in HOLDOUT:
        for arm in ARMS:
            path=root/"transfer"/b[0]/arm
            r=check(path,b);r["arm"]=arm
            if arm==ARMS[2]:
                r["candidate_unchanged"]=candidate_files(path/"candidate")==manifest
                if not r["candidate_unchanged"]:
                    r["status"]="FAIL"; r["mismatched_fields"].append("frozen candidate integrity")
            results.append(r)
    counts={arm:sum(r["status"]=="PASS" for r in results if r["arm"]==arm) for arm in ARMS}
    print(json.dumps({"results":results,"pass_counts":counts,"tasks_per_arm":len(HOLDOUT),
                      "note":"Candidate file preservation is not proof it was invoked. Verify reuse with observable evidence."},indent=2))
    return 0 if all(r["status"]=="PASS" for r in results) else 1
def self_test():
    assert amount("10.000")==Decimal("10.00")
    assert amount("0.001") is None and amount("NaN") is None and amount("0") is None
    a=reference(TRAINING[0]); assert a["duplicates_ignored"]==1
    assert a["invoices"][0]["state"]=="paid" and a["invoices"][1]["balance"]=="60.00"
    assert a["pending"]==["P5"]
    b=reference(HOLDOUT[0]); assert b["duplicates_ignored"]==3
    assert b["invoices"][0]["balance"]=="0.01" and b["invoices"][1]["state"]=="paid"
    assert b["invoices"][2]["net_paid"]=="-2.00" and b["invoices"][3]["state"]=="unpaid"
    assert b["pending"]==["T8"]
    c=reference(HOLDOUT[1]); assert c["duplicates_ignored"]==1
    assert c["invoices"][0]["state"]=="paid" and c["invoices"][2]["balance"]=="-1.00"
    assert {i["payment_id"]:i["reason"] for i in c["issues"]}["R8"]=="CONFLICTING_PAYMENT_ID"
    assert {i["payment_id"]:i["reason"] for i in c["issues"]}["R9"]=="INVALID_AMOUNT"
    print("Reference smoke checks passed")
def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command",choices=["prepare-training","grade-training","prepare-transfer","grade-transfer","self-test"])
    parser.add_argument("root",nargs="?",type=Path)
    args=parser.parse_args()
    if args.command=="self-test": self_test(); return 0
    if args.root is None: parser.error("root required")
    root=args.root.resolve()
    if args.command=="prepare-training": prepare_training(root)
    elif args.command=="prepare-transfer": prepare_transfer(root)
    elif args.command=="grade-training": return grade_training(root)
    elif args.command=="grade-transfer": return grade_transfer(root)
    return 0
if __name__=="__main__":
    try: sys.exit(main())
    except (OSError,ValueError) as e: print("ERROR:",e,file=sys.stderr);sys.exit(2)
