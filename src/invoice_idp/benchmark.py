"""Run matched extractions; quantify field accuracy and human-review tradeoffs."""
from __future__ import annotations
from pathlib import Path
import csv
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from .corpus import FIELDS, generate
from .reader import read_pdf
from .extract import extract, validate

THRESHOLDS=(0.,.50,.65,.75,.80,.85,.90,.95)
METHODS=("baseline","layout")

def evaluate(rows, threshold=.80):
    if not rows: raise ValueError("empty evaluation")
    n=len(rows); total_fields=n*len(FIELDS)
    correct=sum(r["correct_fields"] for r in rows)
    errors=sum(r["unsafe"] for r in rows)
    reviewed=sum(bool(validate(r["raw"],threshold)["review"]) for r in rows)
    caught=sum(r["unsafe"] and validate(r["raw"],threshold)["review"] for r in rows)
    accepted=n-reviewed
    unsafe_accepted=errors-caught
    return dict(n=n,field_accuracy=correct/total_fields,
        exact_document_accuracy=sum(r["correct_fields"]==len(FIELDS) for r in rows)/n,
        review_rate=reviewed/n, coverage=accepted/n,
        unsafe_documents=errors, unsafe_accepted=unsafe_accepted,
        review_recall=caught/errors if errors else None,
        accepted_risk=unsafe_accepted/accepted if accepted else None,
        valid_auto_accept_rate=sum(not r["unsafe"] and not validate(r["raw"],threshold)["review"] for r in rows)/(n-errors) if n>errors else None)

def run(data: Path, output: Path, per_template=30):
    manifest=generate(data,per_template)
    output.mkdir(parents=True,exist_ok=True)
    rows=[]
    for m in manifest:
        try:
            words,source=read_pdf(data/m["file"])
        except (OSError,ValueError,RuntimeError) as exc:
            words=[]; source="failed"
        # Treat OCR process failures as operational failures, not hidden benchmark successes.
        for method in METHODS:
            raw=extract(words,method)
            correct=sum(raw["values"][f]==m["expected"][f] for f in FIELDS)
            rows.append({**m,"method":method,"source":source,"raw":raw,
                "correct_fields":correct,"unsafe":(correct!=len(FIELDS) or m["fault"]!="none")})
    # Fixed threshold, selected before benchmark; entire curve reported separately.
    summaries=[]
    for split in ("dev","test"):
        for method in METHODS:
            subset=[r for r in rows if r["split"]==split and r["method"]==method]
            summaries.append(dict(split=split,method=method,group="all",**evaluate(subset)))
            for key in ("native","clean_scan","degraded_scan"):
                summaries.append(dict(split=split,method=method,group=key,**evaluate([r for r in subset if r["scan"]==key])))
    curves=[dict(split=split,method=method,threshold=t,**evaluate([r for r in rows if r["split"]==split and r["method"]==method],t))
            for split in ("dev","test") for method in METHODS for t in THRESHOLDS]
    field_metrics=[]
    for split in ("dev","test"):
        for method in METHODS:
            subset=[r for r in rows if r["split"]==split and r["method"]==method]
            for f in FIELDS:
                field_metrics.append(dict(split=split,method=method,field=f,n=len(subset),
                    accuracy=sum(r["raw"]["values"][f]==r["expected"][f] for r in subset)/len(subset)))
    audit=[]
    for r in rows:
        reviewed=validate(r["raw"])
        audit.append(dict(doc_id=r["doc_id"],split=r["split"],template=r["template"],scan=r["scan"],method=r["method"],
            fault=r["fault"],source=r["source"],correct_fields=r["correct_fields"],unsafe=r["unsafe"],
            review=reviewed["review"],score=reviewed["score"],issues=";".join(reviewed["issues"])))
    for name,table in (("summary",summaries),("thresholds",curves),("fields",field_metrics),("decisions",audit)):
        with (output/f"{name}.csv").open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(table[0]),lineterminator="\n");w.writeheader();w.writerows(table)
    # Serialized evidence for every document/method permits independent metric recomputation.
    (output/"extractions.jsonl").write_text("".join(json.dumps(r,separators=(",",":"))+"\n" for r in rows))
    (output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    plot(summaries,curves,field_metrics,output)
    return summaries

def plot(summary,curves,fields,output):
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.hashsalt":"invoice-idp"})
    colors={"baseline":"#9AA7B1","layout":"#176D73"}
    fig,ax=plt.subplots(figsize=(8,4.2))
    groups=["native","clean_scan","degraded_scan"]
    for j,method in enumerate(METHODS):
        vals=[next(r["field_accuracy"] for r in summary if r["split"]=="test" and r["method"]==method and r["group"]==g) for g in groups]
        bars=ax.bar([i+(.33*j-.165) for i in range(3)],vals,.31,label=method.title(),color=colors[method])
        ax.bar_label(bars,labels=[f"{v:.0%}" for v in vals],padding=3)
    ax.set_xticks(range(3),["Native PDF","Clean scan","Degraded scan"]);ax.set_ylim(0,1.12);ax.set_ylabel("Exact field accuracy");ax.set_title("Held-out templates | Extraction by document quality",loc="left",weight="bold");ax.legend(frameon=False,loc="lower left");fig.tight_layout();fig.savefig(output/"accuracy.svg",metadata={"Date":None});plt.close(fig)
    fig,ax=plt.subplots(figsize=(7.5,4.4))
    for method in METHODS:
        rs=[r for r in curves if r["split"]=="test" and r["method"]==method]
        ax.plot([r["threshold"] for r in rs],[r["coverage"] for r in rs],marker="o",label=method.title(),color=colors[method])
    ax.axvline(.8,color="#6B7280",linestyle="--",linewidth=1)
    ax.text(.79,.53,"Default 0.80",ha="right",color="#4B5563",fontsize=9)
    ax.set(xlim=(-.03,1.03),ylim=(0,.60),xlabel="Minimum heuristic score",ylabel="Automatic coverage")
    ax.set_title("Held-out templates | Review threshold sensitivity",loc="left",weight="bold")
    note="No unsafe accepted records at any evaluated threshold" if all(r["unsafe_accepted"]==0 for r in curves if r["split"]=="test") else "See thresholds.csv for observed accepted risk."
    ax.text(.0,.56,note,fontsize=9,color="#4B5563")
    ax.legend(frameon=False);ax.grid(alpha=.16);fig.tight_layout();fig.savefig(output/"risk_coverage.svg",metadata={"Date":None});plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4.8))
    for j,method in enumerate(METHODS):
        rs=[r for r in fields if r["split"]=="test" and r["method"]==method]
        vals=[r["accuracy"] for r in rs]
        ax.barh([i+(.32*j-.16) for i in range(len(FIELDS))],vals,.30,label=method.title(),color=colors[method])
    ax.set_yticks(range(len(FIELDS)),[f.replace("_"," ").title() for f in FIELDS]);ax.invert_yaxis();ax.set_xlim(0,1.05)
    ax.set_xlabel("Exact field accuracy");ax.set_title("Held-out templates | Field-level performance",loc="left",weight="bold");ax.legend(frameon=False,loc="lower right");fig.tight_layout();fig.savefig(output/"field_accuracy.svg",metadata={"Date":None});plt.close(fig)
