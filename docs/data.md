# Data provenance and benchmark design

The dataset consists entirely of procedurally generated fictional invoices. No external documents, customer records, personal data, proprietary code, or model APIs are used. The generator produces 120 one-page USD/EUR PDFs with 8 target fields; the manifest stores the expected values. Monetary quantities use integer cents. Each PDF is visible in the generated data directory. Files are reproducible from seed 4203; raster rendering and OCR may vary with platform/version.

Four layouts: linen (inline), slate (two-column panels with values below labels), cedar (label/value columns), marble (alternate panel labels). Linen/slate are development templates and cedar/marble are the evaluation templates; IDs and documents do not overlap. All supported label synonyms are specified by design rather than inferred from external data; the generated evaluation layouts are known to the experiment author. This is a controlled template-level transfer check, **not a blind test of unfamiliar document layouts or vocabulary**.

Each template supplies 10 native PDFs, 10 clean image-only PDFs (170 dpi), and 10 degraded image-only PDFs (105 dpi, reduced contrast, blur, and small rotation). There are 18 unmodified and 12 source-fault cases per template: three instances each of missing due date, inconsistent total, due date before invoice date, and conflicting totals. Fault and quality schedules are deterministic; this is not a representative population sample. Amounts, vendor strings, dates, and IDs are pseudorandom; the target value for duplicate conflicting totals is the original total, but review is mandatory regardless of which value is selected.

The primary score gives a correct match when both reference and output are null, while completeness validation still requires review. USD amounts have a dollar sign; EUR values are unmarked and currency is supplied separately. No locale-specific decimal commas, multi-page line item tables, handwriting, or international tax rules are tested. All generated invoices are marked as fictional.

## Public-data extension

A future domain-transfer study could evaluate appropriately licensed external examples after confirming redaction, rights, and field definitions. One candidate is the [FATURA dataset record](https://zenodo.org/record/8261508). No external dataset was downloaded or used; no accuracy is claimed on public documents.
