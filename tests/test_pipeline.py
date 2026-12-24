from pathlib import Path
import tempfile
import unittest
import shutil
from invoice_idp.corpus import generate, FIELDS
from invoice_idp.reader import Word, lines, read_pdf
from invoice_idp.extract import normalize, extract, validate
from invoice_idp.benchmark import evaluate

def word(text,x,y,page=1,confidence=1.):
    return Word(text,x,y,x+.025,y+.012,confidence,page)

class PipelineTests(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(normalize("total","$1,200.00"),"1200.00")
        self.assertIsNone(normalize("total","1200.0"))
        self.assertEqual(normalize("due_date","Jan 02, 2025"),"2025-01-02")
        self.assertIsNone(normalize("due_date","2025-02-31"))
        self.assertIsNone(normalize("currency","XYZ"))

    def test_layout_below(self):
        words=[word("Vendor",.1,.1),word("Currency",.6,.1),word("Aster",.1,.14),word("USD",.6,.14)]
        self.assertIsNone(extract(words,"baseline")["values"]["vendor"])
        v=extract(words)
        self.assertEqual(v["values"]["vendor"],"Aster")
        self.assertEqual(v["values"]["currency"],"USD")
        self.assertEqual(v["evidence"]["vendor"][0]["relation"],"below")

    def test_page_boundaries(self):
        words=[word("Vendor",.1,.1),word("Aster",.1,.14,page=2)]
        self.assertEqual(len(lines(words)),2)
        self.assertIsNone(extract(words)["values"]["vendor"])

    def test_conflicting_labels(self):
        words=[word("Total:",.1,.1),word("10.00",.3,.1),word("Total:",.1,.2),word("20.00",.3,.2)]
        self.assertIn("conflict:total",extract(words)["issues"])

    def test_label_collision(self):
        words=[word("Subtotal",.1,.1),word("10.00",.3,.1),word("Grand",.1,.2),word("total",.2,.2),word("11.00",.3,.2)]
        r=extract(words)
        self.assertEqual(r["values"]["subtotal"],"10.00")
        self.assertEqual(r["values"]["total"],"11.00")

    def test_validation(self):
        base={"values":dict(invoice_id="INV-123456",vendor="Aster",invoice_date="2025-02-01",due_date="2025-01-01",subtotal="10.00",tax="1.00",total="12.00",currency="USD"),"score":.98,"issues":[]}
        checked=validate(base)
        self.assertEqual(set(checked["issues"]),{"arithmetic","date_order"})
        self.assertTrue(checked["review"])
        self.assertEqual(base["issues"],[])

    def test_low_score_and_missing(self):
        self.assertTrue(validate(extract([]))["review"])
        self.assertEqual(extract([])["score"],0)
        with self.assertRaises(ValueError): validate(extract([]),1.1)

    def test_corpus_and_native_extraction(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            first=generate(root,3)
            second=generate(root,3)
            self.assertEqual(first,second)
            self.assertFalse({r["template"] for r in first if r["split"]=="dev"} & {r["template"] for r in first if r["split"]=="test"})
            for r in first:
                if r["scan"]=="native":
                    words,source=read_pdf(root/r["file"])
                    self.assertEqual(source,"native")
                    self.assertEqual(extract(words)["values"],r["expected"])

    @unittest.skipUnless(shutil.which("tesseract"),"Tesseract integration")
    def test_clean_scan(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            r=next(r for r in generate(root,3) if r["scan"]=="clean_scan" and r["template"]=="linen")
            words,source=read_pdf(root/r["file"])
            self.assertEqual(source,"ocr")
            self.assertEqual(extract(words)["values"],r["expected"])

    def test_semantic_blind_spot(self):
        # A plausible wrong supplier can satisfy formal rules. This is an intentional limitation.
        v=dict(invoice_id="INV-123456",vendor="Wrong Trading",invoice_date="2025-01-01",due_date="2025-02-01",subtotal="10.00",tax="1.00",total="11.00",currency="USD")
        result={"values":v,"score":.98,"issues":[]}
        self.assertFalse(validate(result)["review"])
        self.assertNotEqual(v["vendor"],"Aster Supply")

    def test_undefined_risk(self):
        r={"correct_fields":0,"unsafe":True,"raw":extract([])}
        result=evaluate([r])
        self.assertEqual(result["coverage"],0)
        self.assertIsNone(result["accepted_risk"])
        self.assertEqual(result["review_recall"],1)

if __name__=="__main__": unittest.main()
