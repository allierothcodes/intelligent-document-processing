"""Extract normalized word coordinates from native PDF text or Tesseract TSV."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import csv
import io
import subprocess
import tempfile
import pdfplumber

@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    confidence: float
    page: int

def read_pdf(path: Path) -> tuple[list[Word],str]:
    words=[]; sources=set()
    with pdfplumber.open(path) as pdf:
        if not 1<=len(pdf.pages)<=20: raise ValueError("Supported page count: 1–20")
        for p,page in enumerate(pdf.pages,1):
            native=page.extract_words()
            if len(native)>=12:
                sources.add("native")
                words.extend(Word(w["text"],w["x0"]/page.width,w["top"]/page.height,
                    w["x1"]/page.width,w["bottom"]/page.height,1.,p) for w in native)
                continue
            sources.add("ocr")
            with tempfile.TemporaryDirectory() as tmp:
                image=Path(tmp)/"page.png"
                im=page.to_image(resolution=200).original
                im.save(image)
                result=subprocess.run(["tesseract",str(image),"stdout","--psm","11","tsv"],
                    capture_output=True,text=True,check=True,timeout=60)
                for row in csv.DictReader(io.StringIO(result.stdout),delimiter="\t"):
                    if not row["text"].strip() or int(row["level"])!=5: continue
                    x,y,w,h=(int(row[k]) for k in ("left","top","width","height"))
                    words.append(Word(row["text"],x/im.width,y/im.height,(x+w)/im.width,
                    (y+h)/im.height,max(0.,float(row["conf"])/100),p))
    return words,"+".join(sorted(sources))

def lines(words: list[Word]) -> list[list[Word]]:
    """Cluster on vertical midpoint, then sort horizontally; never join pages."""
    groups=[]
    for w in sorted(words,key=lambda w:(w.page,(w.y0+w.y1)/2,w.x0)):
        if groups and w.page==groups[-1][0].page:
            prev=groups[-1]
            center=sum((a.y0+a.y1)/2 for a in prev)/len(prev)
            if abs((w.y0+w.y1)/2-center)<.009:
                prev.append(w); continue
        groups.append([w])
    return [sorted(g,key=lambda w:w.x0) for g in groups]
