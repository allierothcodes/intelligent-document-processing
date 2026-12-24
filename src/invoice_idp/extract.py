"""Two extractors and explicit, conservative review logic."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
import re
from .reader import Word,lines
from .corpus import FIELDS

ALIASES={
"invoice_id": ("invoice number","invoice id","invoice no","reference"),
"vendor": ("vendor name","vendor","supplier","seller"),
"invoice_date": ("invoice date","issue date","date issued","issued"),
"due_date": ("due date","payment due","due on","pay by"),
"subtotal": ("subtotal","net amount","net total"),
"tax": ("sales tax","tax amount","tax","vat"),
"total": ("grand total","total payable","amount due","total"),
"currency": ("currency code","currency"),
}
LABELS=sorted([(a,f) for f,aliases in ALIASES.items() for a in aliases],key=lambda t:-len(t[0]))
MONEY={"subtotal","tax","total"}

def normalize(field: str, text: str) -> str | None:
    text=text.strip(" :;|")
    if field in MONEY:
        cleaned=text.replace("$","").replace(",","").strip()
        if not re.fullmatch(r"\d+\.\d{2}",cleaned): return None
        try: return f"{Decimal(cleaned):.2f}"
        except InvalidOperation: return None
    if field.endswith("_date"):
        for fmt in ("%Y-%m-%d","%b %d, %Y","%B %d, %Y","%m/%d/%Y"):
            try: return datetime.strptime(text,fmt).date().isoformat()
            except ValueError: pass
        return None
    if field=="invoice_id":
        return text.upper() if re.fullmatch(r"[A-Za-z]{2,8}-\d{5,9}",text) else None
    if field=="currency": return text.upper() if text.upper() in ("USD","EUR","GBP","CAD") else None
    if field=="vendor": return " ".join(text.split()) if re.fullmatch(r"[A-Za-z][A-Za-z .&'-]{2,60}",text) else None
    return None

@dataclass(frozen=True)
class Candidate:
    value: str
    source_text: str
    page: int
    box: tuple[float,float,float,float]
    score: float
    relation: str

def candidate(field, words, relation):
    if not words: return None
    raw=" ".join(w.text for w in words)
    val=normalize(field,raw)
    if val is None: return None
    score=min(w.confidence for w in words)*(0.98 if relation=="right" else .90)
    return Candidate(val,raw,words[0].page,
       (min(w.x0 for w in words),min(w.y0 for w in words),max(w.x1 for w in words),max(w.y1 for w in words)),
       round(score,4),relation)

def _labels(row):
    """Find longest known label at each position, preferring exact word sequences."""
    found=[]; i=0
    while i<len(row):
        matched=None
        for alias,field in LABELS:
            n=len(alias.split())
            if " ".join(w.text.lower().strip(":") for w in row[i:i+n])==alias:
                matched=(i,i+n,field); break
        if matched: found.append(matched); i=matched[1]
        else: i+=1
    return found

def extract(words: list[Word], method: str="layout") -> dict:
    if method not in ("baseline","layout"): raise ValueError("unknown method")
    rows=lines(words); candidates={f:[] for f in FIELDS}
    for ri,row in enumerate(rows):
        labs=_labels(row)
        for li,(start,end,field) in enumerate(labs):
            stop=labs[li+1][0] if li+1<len(labs) else len(row)
            # Baseline accepts same-row values only, including unlabeled spacing.
            c=candidate(field,row[end:stop],"right")
            if c: candidates[field].append(c); continue
            if method=="baseline": continue
            if end<stop: continue # Don't silently substitute another row for malformed text.
            x=row[start].x0
            next_x=row[labs[li+1][0]].x0 if li+1<len(labs) else min(1,x+.44)
            for next_row in rows[ri+1:]:
                if next_row[0].page!=row[0].page: break
                dy=next_row[0].y0-row[start].y0
                if dy>.065: break
                if dy<.012: continue
                region=[w for w in next_row if x-.025<=w.x0<next_x-.02]
                if not region: continue
                if _labels(region): break
                c=candidate(field,region,"below")
                if c: candidates[field].append(c)
                break
    result={}; evidence={}; issues=[]
    for field,cs in candidates.items():
        ranked=sorted(cs,key=lambda c:-c.score)
        if not ranked:
            result[field]=None; evidence[field]=[]; issues.append("missing:"+field); continue
        result[field]=ranked[0].value; evidence[field]=[asdict(c) for c in ranked]
        if len({c.value for c in cs})>1: issues.append("conflict:"+field)
    return {"values":result,"evidence":evidence,"issues":issues,
            "score": min((ev[0]["score"] if ev else 0 for ev in evidence.values()),default=0.)}

def validate(result: dict, threshold: float=.80) -> dict:
    if not 0<=threshold<=1: raise ValueError("threshold must be in [0, 1]")
    issues=list(result["issues"]); v=result["values"]
    if all(v[f] is not None for f in MONEY):
        if Decimal(v["subtotal"])+Decimal(v["tax"])!=Decimal(v["total"]):
            issues.append("arithmetic")
    if v["invoice_date"] and v["due_date"] and v["due_date"]<v["invoice_date"]: issues.append("date_order")
    if result["score"]<threshold: issues.append("low_score")
    return {**result,"issues":issues,"review":bool(issues)}
