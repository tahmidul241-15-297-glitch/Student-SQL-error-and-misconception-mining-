# results/

Files here are produced by `python src/analyze.py` and `python src/evaluate.py`.
**The committed copies come from the INVENTED sample (`data/sample_synthetic.csv`)**. They show that the
pipeline runs; they are not findings about real students. Regenerate them from the real, anonymized data
for the final report.

| File | Content |
|---|---|
| `tool_labels.csv` | Categories, rule ids, execution status and feedback text per submission |
| `metrics.csv` | Per-category support, TP/FP/FN, precision, recall, F1, kappa |
| `frequency.csv`, `frequency.png` | Gold vs tool label counts per category |
