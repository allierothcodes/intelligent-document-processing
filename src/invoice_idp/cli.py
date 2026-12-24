from pathlib import Path
import argparse
import json
from .reader import read_pdf
from .extract import extract,validate
from .benchmark import run

def main():
    p=argparse.ArgumentParser(description="Evidence-based invoice processing")
    sub=p.add_subparsers(dest="command",required=True)
    e=sub.add_parser("extract"); e.add_argument("pdf",type=Path); e.add_argument("--threshold",type=float,default=.8)
    b=sub.add_parser("benchmark"); b.add_argument("--data",type=Path,default=Path("data/generated"));b.add_argument("--output",type=Path,default=Path("results"));b.add_argument("--per-template",type=int,default=30)
    a=p.parse_args()
    if a.command=="extract":
        words,source=read_pdf(a.pdf)
        print(json.dumps({"source":source,**validate(extract(words),a.threshold)},indent=2))
    else:
        if a.per_template<3: p.error("--per-template must be >=3")
        for row in run(a.data,a.output,a.per_template):
            if row["group"]=="all": print(json.dumps(row))

if __name__=="__main__": main()
