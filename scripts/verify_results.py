"""Independent audit of saved rows (no imports from invoice_idp)."""
import argparse
import csv
import json
import math
from decimal import Decimal
from pathlib import Path
from collections import Counter

def verify(root):
    rows=[json.loads(line) for line in (root/"extractions.jsonl").read_text().splitlines()]
    manifest=json.loads((root/"manifest.json").read_text())
    expected={m["doc_id"]:m for m in manifest}
    assert len(expected)==len(manifest)
    assert Counter((r["doc_id"],r["method"]) for r in rows)==Counter((i,m) for i in expected for m in ("baseline","layout"))
    for r in rows:
        m=expected[r["doc_id"]]
        for key in ("expected","split","template","scan","fault"):
            assert r[key]==m[key]
        values=r["raw"]["values"]
        assert set(values)==set(m["expected"])
        equal=sum(value==m["expected"][field] for field,value in values.items())
        assert equal==r["correct_fields"]
        assert r["unsafe"]==(equal!=len(values) or m["fault"]!="none")
        for k,v in values.items():
            ev=r["raw"]["evidence"][k]
            assert (v is None and not ev) or (v==ev[0]["value"])
            for c in ev:
                x0,y0,x1,y1=c["box"]
                assert 0<=x0<x1<=1 and 0<=y0<y1<=1
                assert 0<=c["score"]<=1
        score=min(c[0]["score"] if c else 0 for c in r["raw"]["evidence"].values())
        assert r["raw"]["score"]==score

    def review(r,t):
        values=r["raw"]["values"]
        conflict=any(len(set(c["value"] for c in cs))>1 for cs in r["raw"]["evidence"].values())
        invalid=any(v is None for v in values.values())
        if all(values[f] is not None for f in ("subtotal","tax","total")):
            invalid |= Decimal(values["subtotal"])+Decimal(values["tax"])!=Decimal(values["total"])
        if values["invoice_date"] and values["due_date"]:
            invalid |= values["invoice_date"]>values["due_date"]
        return bool(invalid or conflict or r["raw"]["score"]<t)

    def check(record, selected, t):
        n=len(selected)
        accept=[r for r in selected if not review(r,t)]
        bad=[r for r in selected if r["unsafe"]]
        missed=sum(r["unsafe"] for r in accept)
        observed={
            "n":n,"field_accuracy":sum(r["correct_fields"] for r in selected)/(8*n),
            "exact_document_accuracy":sum(r["correct_fields"]==8 for r in selected)/n,
            "review_rate":1-len(accept)/n,"coverage":len(accept)/n,
            "unsafe_documents":len(bad),"unsafe_accepted":missed,
            "review_recall":1-missed/len(bad) if bad else None,
            "accepted_risk":missed/len(accept) if accept else None,
            "valid_auto_accept_rate":(len(accept)-missed)/(n-len(bad)) if n>len(bad) else None,
        }
        for key,v in observed.items():
            assert (v is None and record[key]=="") or (v is not None and math.isclose(float(record[key]),v,abs_tol=1e-12)),(record,key,v)
    metric_rows=0
    for filename in ("summary.csv","thresholds.csv"):
        for record in csv.DictReader((root/filename).open()):
            selected=[r for r in rows if r["split"]==record["split"] and r["method"]==record["method"] and (record.get("group","all") in ("all",r["scan"]))]
            check(record,selected,float(record.get("threshold",.8)));metric_rows+=1
    for record in csv.DictReader((root/"fields.csv").open()):
        selected=[r for r in rows if r["split"]==record["split"] and r["method"]==record["method"]]
        field=record["field"]
        acc=sum(r["raw"]["values"][field]==r["expected"][field] for r in selected)/len(selected)
        assert int(record["n"])==len(selected) and math.isclose(float(record["accuracy"]),acc)
        metric_rows+=1
    decisions=list(csv.DictReader((root/"decisions.csv").open()))
    by_key={(r["doc_id"],r["method"]):r for r in rows}
    assert len(decisions)==len(rows)
    assert len({(d["doc_id"],d["method"]) for d in decisions})==len(rows)
    for d in decisions:
        r=by_key[d["doc_id"],d["method"]]
        assert (d["review"]=="True")==review(r,.8)
        assert (d["unsafe"]=="True")==r["unsafe"]
        assert int(d["correct_fields"])==r["correct_fields"]
    print(f"Verified {len(manifest)} documents, {len(rows)} extraction records, {len(rows)*8} field comparisons, {metric_rows} metric rows, and {len(decisions)} review decisions.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("results",nargs="?",type=Path,default=Path("results"));verify(p.parse_args().results)
