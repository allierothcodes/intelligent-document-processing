"""Create deterministic fictional documents; never ingest personal information."""
from __future__ import annotations
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import json
import random
import tempfile
import pdfplumber
from PIL import ImageFilter, ImageEnhance
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

FIELDS = ("invoice_id", "vendor", "invoice_date", "due_date", "subtotal", "tax", "total", "currency")
TEMPLATES = {
    "linen": ("dev", "inline", ("Invoice number", "Vendor", "Invoice date", "Due date", "Subtotal", "Tax", "Total", "Currency")),
    "slate": ("dev", "below", ("Invoice ID", "Supplier", "Issued", "Payment due", "Net amount", "Sales tax", "Amount due", "Currency")),
    "cedar": ("test", "columns", ("Reference", "Seller", "Issue date", "Due on", "Net total", "Tax amount", "Grand total", "Currency code")),
    "marble": ("test", "below", ("Invoice no", "Vendor name", "Date issued", "Pay by", "Subtotal", "VAT", "Total payable", "Currency")),
}
FAULTS = ("none", "none", "none", "none", "missing", "arithmetic", "date_order", "conflict", "none", "none")

def _amount(cents: int) -> str:
    return f"{Decimal(cents) / 100:.2f}"

def _render(path: Path, template: str, values: dict, fault: str, index: int) -> None:
    _, style, labels = TEMPLATES[template]
    c = canvas.Canvas(str(path), pagesize=(612, 792), invariant=1)
    c.setTitle("Fictional invoice — generated benchmark")
    c.setFillColorRGB(.10,.17,.25)
    c.rect(0, 720, 612, 72, fill=1, stroke=0)
    c.setFillColorRGB(1,1,1); c.setFont("Helvetica-Bold", 24)
    c.drawString(44, 749, "INVOICE")
    c.setFont("Helvetica", 10); c.drawRightString(568, 749, "DEMONSTRATION DOCUMENT")
    c.setFillColorRGB(.12,.18,.23)
    for k,(field,label) in enumerate(zip(FIELDS,labels)):
        val = values[field]
        if val is None: continue
        if field in ("invoice_date","due_date") and template in ("slate","cedar"):
            val = date.fromisoformat(val).strftime("%b %d, %Y")
        if field in ("subtotal","tax","total"): val = f"${Decimal(val):,.2f}" if values["currency"]=="USD" else f"{Decimal(val):,.2f}"
        if style == "inline":
            x,y=44, 684-k*52
            c.setFont("Helvetica", 11); c.drawString(x,y,f"{label}: {val}")
        elif style == "columns":
            x,y=44,684-k*52
            c.setFont("Helvetica-Bold",10); c.drawString(x,y,label)
            c.setFont("Helvetica",12); c.drawString(x+225,y,val)
            c.setStrokeColorRGB(.83,.86,.88); c.line(x,y-12,568,y-12)
        else:
            x,y=44+(k%2)*280, 680-(k//2)*100
            c.setFont("Helvetica-Bold",10); c.drawString(x,y,label)
            c.setFont("Helvetica",12); c.drawString(x,y-25,val)
    if fault=="conflict":
        c.setFont("Helvetica",11); c.drawString(44,190, f"{labels[6]}: 9999.99")
    c.setFont("Helvetica",9); c.drawString(44,90,"Fictional example. No payment requested.")
    c.drawString(44,74,f"Document batch {index:04d}")
    c.showPage(); c.save()

def generate(root: Path, per_template: int=30, seed: int=4203) -> list[dict]:
    """Generate a fixed template-level split. Faults are invalid or ambiguous source documents."""
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    rng=random.Random(seed); manifest=[]
    for template,(split,_,_) in TEMPLATES.items():
        for i in range(per_template):
            doc_id=f"{template}-{i:03d}"
            issue=date(2025,1,1)+timedelta(days=rng.randrange(365))
            subtotal=rng.randrange(5000,485000)
            tax=(subtotal*7+50)//100
            vals=dict(invoice_id=f"INV-{rng.randrange(100000,999999)}",
                vendor=f"{rng.choice(['Aster','Cobalt','Juniper','Meridian','Willow','Quartz'])} {rng.choice(['Supply','Works','Studio','Trading'])}",
                invoice_date=str(issue), due_date=str(issue+timedelta(days=30)),
                subtotal=_amount(subtotal), tax=_amount(tax), total=_amount(subtotal+tax),
                currency=rng.choice(["USD","EUR"]))
            fault=FAULTS[i%len(FAULTS)]
            if fault=="missing": vals["due_date"]=None
            elif fault=="arithmetic": vals["total"]=_amount(subtotal+tax+1000)
            elif fault=="date_order": vals["due_date"]=str(issue-timedelta(days=1))
            scan=("native","clean_scan","degraded_scan")[i%3]
            path=root/f"{doc_id}.pdf"
            if scan=="native": _render(path,template,vals,fault,i)
            else:
                with tempfile.TemporaryDirectory() as tmp:
                    native=Path(tmp)/"native.pdf"; _render(native,template,vals,fault,i)
                    with pdfplumber.open(native) as pdf:
                        im=pdf.pages[0].to_image(resolution=170 if scan=="clean_scan" else 105).original.convert("RGB")
                    if scan=="degraded_scan":
                        im=ImageEnhance.Contrast(im).enhance(.55).filter(ImageFilter.GaussianBlur(.8))
                        im=im.rotate(0.9 if i%2 else -0.9,fillcolor="white")
                    c=canvas.Canvas(str(path),pagesize=(612,792),invariant=1)
                    c.drawImage(ImageReader(im),0,0,612,792); c.save()
            manifest.append(dict(doc_id=doc_id, file=path.name, template=template, split=split, scan=scan,
                                 fault=fault, expected=vals))
    (root/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    return manifest
