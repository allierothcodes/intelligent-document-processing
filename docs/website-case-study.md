# Intelligent Document Processing

**Python · Document AI · OCR · Data Quality · Human-in-the-Loop Systems**

Developed a local document-processing framework designed to transform unstructured invoice PDFs into validated, structured records. The pipeline combines native PDF text extraction, optical character recognition, spatial layout analysis and typed field normalization to process both digitally generated and scanned documents. Each extracted value retains traceable source evidence, including its original text and position, while a separate validation layer checks data completeness, conflicting values, arithmetic consistency and date relationships to identify records requiring human review.

A controlled evaluation used 120 generated fictional invoices across four layouts and three document-quality conditions. On 60 documents from two held-out template groups, layout-aware extraction achieved 95.83% exact field accuracy compared with 49.38% for a same-row baseline, and increased automatic processing coverage from 15.00% to 31.67% under a conservative review policy. All 31 unsafe cases identified for the layout-aware pipeline were routed to review in this reference run. The benchmark explicitly distinguishes extraction accuracy from operational reliability; the findings demonstrate performance on a controlled synthetic corpus, not production-level safety or generalization.

The project includes a modular Python package, reproducible document generation, field-level and document-level evaluation, review-threshold sensitivity analysis, evidence-rich JSON output, analytical visualizations, independent verification scripts, automated tests and continuous integration.
