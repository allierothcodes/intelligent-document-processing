# Intelligent Document Processing

A reproducible document-understanding pipeline that extracts invoice fields, preserves source evidence, validates consistency, and routes uncertain or invalid documents to human review.

This project explores a practical question: **Can lightweight layout-aware extraction automate more documents than a same-row parser without silently accepting incorrect or inconsistent records?**

It runs locally using native PDF parsing and Tesseract OCR. No paid APIs, cloud models, employer material, or confidential documents are used.

## Results

Reference run: 120 fictional documents, four templates, 60 evaluation documents on two different templates; eight fields per document. Threshold 0.80.

| Evaluation metric | Same-row baseline | Layout-aware |
|---|---:|---:|
| Exact field accuracy | 49.38% | 95.83% |
| All fields exact | 40.00% | 73.33% |
| Automatic coverage | 15.00% (9/60) | 31.67% (19/60) |
| Unsafe cases flagged | 45/45 | 31/31 |
| Unsafe accepted | 0/9 | 0/19 |

![Extraction accuracy by document quality](results/accuracy.svg)

The layout-aware parser substantially improved accuracy, especially for below-label fields. On held-out native, clean-scan and degraded-scan documents its field accuracy was 99.38%, 98.13% and 90.00%, respectively. The conservative gate accepted only one of 20 degraded scans.

![Field-level performance](results/field_accuracy.svg)

At the default score threshold the layout-aware gate reviewed 41/60 records. All observed unsafe cases were flagged, but the small and synthetic evaluation does not establish safety or accuracy in production. The rules-only gate (threshold 0) accepted 29/60 without observed unsafe acceptances, so the additional score cutoff reduced automation without measurable benefit in this benchmark. The cutoff is illustrative, not calibrated.

![Risk and coverage](results/risk_coverage.svg)

### Cross-platform reproduction

A December 29, 2026 macOS run (Python 3.13.7, Tesseract 5.5.2, pdfplumber 0.11.11) passed all 11 tests, both independent result audits, a full 120-document benchmark and notebook execution. On the 60 evaluation documents, layout-aware field accuracy was 96.25%, exact document accuracy was 78.33% and coverage was 41.67% (25/60), with no observed unsafe acceptances. The original reference figures above remain unchanged. OCR and PDF-rendering versions can affect extraction and the heuristic review gate; these results do not establish production safety.

## Pipeline

```mermaid
flowchart LR
 A[PDF page] --> B{Native text?}
 B -->|Yes| C[PDF words + boxes]
 B -->|No| D[Tesseract OCR + boxes]
 C --> E[Label + layout extraction]
 D --> E
 E --> F[Normalize typed values]
 F --> G[Evidence and rule validation]
 G --> H{Review required?}
 H -->|Yes| I[Human review queue record]
 H -->|No| J[Candidate structured record]
```

The output is JSON, with eight typed fields, candidate text/coordinates, score, reason codes and a review decision. The routing decision is not a payment authorization.

## Reproduce

Requires Python 3.10+ and Tesseract installed locally. On macOS: `brew install tesseract`; Ubuntu: `sudo apt-get install tesseract-ocr`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[notebook]'
python -m unittest discover -s tests -v
invoice-idp benchmark --data data/generated --output build/reproduced
python scripts/verify_results.py build/reproduced
invoice-idp extract data/generated/cedar-000.pdf
jupyter notebook notebooks/analysis.ipynb
```

To audit the saved reference results without rerunning OCR: `python scripts/verify_results.py`. The generator creates PDFs and manifest locally. The CLI never uploads documents. OCR version differences can change results; see [reference environment](docs/reference-environment.txt).

## Repository map

- `src/invoice_idp/` — document generation, PDF/OCR reading, extraction, validation, benchmarking and CLI.
- `tests/` — unit and PDF/OCR integration tests.
- `scripts/verify_results.py` — independent calculation audit.
- `results/` — field metrics, per-record decisions, raw candidate evidence, labels, threshold analysis and figures.
- `notebooks/analysis.ipynb` — compact analysis of saved reference outputs.
- `docs/` — data provenance, methodology, limitations, website case study, publication review.

## Scope and limitations

The corpus is synthetic with known label vocabulary and controlled templates; held-out templates are not a blind industry benchmark. Exact accuracy includes null matches on intentionally missing values, while the review gate treats missing values as invalid. Arithmetic and formal checks cannot detect a plausible incorrect supplier or invoice number. The heuristic score is not a probability. No claim is made about real vendor documents, line-item extraction, fraud detection or generalization to unfamiliar layouts.

See [data provenance](docs/data.md) and [methodology](docs/methodology.md) before interpreting results. A public-data validation study is a logical next step rather than a completed deliverable.

## Copyright & usage

Copyright © 2026 Allie Roth. All rights reserved in original material to the extent those rights are held.

This repository is prepared for professional portfolio and technical evaluation purposes. AI assistance was used for collaborative implementation and documentation. No open-source license is granted. Except as permitted by applicable law, GitHub's Terms of Service, or applicable third-party licenses, reproduction, redistribution, modification and commercial use of the original material require prior written permission.

Third-party software remains subject to its respective licenses and terms. Dependencies are installed separately rather than bundled; this notice does not claim exclusive rights in third-party or AI-generated material. The benchmark uses procedurally generated fictional invoices, not external or confidential documents.
