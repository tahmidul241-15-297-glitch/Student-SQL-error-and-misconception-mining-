#!/usr/bin/env python3
"""Evaluate tool labels against human (gold) labels.

Reads  : a submissions CSV with a `gold_labels` column (categories joined by '|',
         empty = correct) and optionally `gold_labels_2` (second annotator),
         plus the tool output written by analyze.py.
Writes : results/metrics.csv, results/frequency.csv, results/frequency.png (if matplotlib is installed)

Metrics (submission level, one binary decision per category):
  precision, recall, F1, Cohen's kappa between the tool and annotator 1,
  and, when `gold_labels_2` exists, kappa between the two annotators.

    python src/evaluate.py --submissions data/sample_synthetic.csv --tool results/tool_labels.csv
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from checker import CATEGORIES

ROOT = Path(__file__).resolve().parent.parent


def split(v: str) -> set[str]:
    return {x for x in (v or "").split("|") if x}


def confusion(gold: list[bool], pred: list[bool]):
    tp = sum(g and p for g, p in zip(gold, pred))
    fp = sum((not g) and p for g, p in zip(gold, pred))
    fn = sum(g and (not p) for g, p in zip(gold, pred))
    tn = sum((not g) and (not p) for g, p in zip(gold, pred))
    return tp, fp, fn, tn


def prf(tp: int, fp: int, fn: int):
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / (tp + fn) if tp + fn else float("nan")
    f = 2 * p * r / (p + r) if (p == p and r == r and p + r) else float("nan")
    return p, r, f


def cohen_kappa(a: list[bool], b: list[bool]) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    tp, fp, fn, tn = confusion(a, b)
    po = (tp + tn) / n
    pe = ((tp + fn) * (tp + fp) + (fp + tn) * (fn + tn)) / (n * n)
    if pe == 1:
        return 1.0 if po == 1 else float("nan")
    return (po - pe) / (1 - pe)


def fmt(x: float) -> str:
    return "n/a" if x != x else f"{x:.3f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--submissions", default=str(ROOT / "data" / "sample_synthetic.csv"))
    ap.add_argument("--tool", default=str(ROOT / "results" / "tool_labels.csv"))
    ap.add_argument("--outdir", default=str(ROOT / "results"))
    ap.add_argument("--no-warnings", action="store_true",
                    help="ignore tool rules of severity 'warning' (needs rule ids in the tool file)")
    args = ap.parse_args(argv)

    from checker import RULES
    with open(args.submissions, newline="", encoding="utf-8") as f:
        subs = {r["submission_id"]: r for r in csv.DictReader(f)}
    with open(args.tool, newline="", encoding="utf-8") as f:
        tool = {r["submission_id"]: r for r in csv.DictReader(f)}
    ids = [i for i in subs if i in tool]

    gold1 = {i: split(subs[i]["gold_labels"]) for i in ids}
    has_second = "gold_labels_2" in next(iter(subs.values())) and any(subs[i]["gold_labels_2"] for i in ids)
    gold2 = {i: split(subs[i].get("gold_labels_2", "")) for i in ids} if has_second else None

    pred = {}
    for i in ids:
        cats = split(tool[i]["categories"])
        if args.no_warnings:
            rules = [r for r in tool[i]["rule_ids"].split("|") if r]
            kept = {RULES[r][0] for r in rules if r in RULES and RULES[r][1] != "warning"}
            cats = {c for c in cats if c in kept or c == "semantic"}
        pred[i] = cats

    rows = []
    for cat in CATEGORIES:
        g = [cat in gold1[i] for i in ids]
        p = [cat in pred[i] for i in ids]
        tp, fp, fn, tn = confusion(g, p)
        pr, rc, f1 = prf(tp, fp, fn)
        row = {"category": cat, "support": sum(g), "tp": tp, "fp": fp, "fn": fn,
               "precision": fmt(pr), "recall": fmt(rc), "f1": fmt(f1),
               "kappa_tool_vs_A1": fmt(cohen_kappa(g, p))}
        if gold2 is not None:
            g2 = [cat in gold2[i] for i in ids]
            row["kappa_A1_vs_A2"] = fmt(cohen_kappa(g, g2))
        rows.append(row)

    # Any-error detection (binary) and exact label-set agreement
    g_any = [bool(gold1[i]) for i in ids]
    p_any = [bool(pred[i]) for i in ids]
    tp, fp, fn, tn = confusion(g_any, p_any)
    pr, rc, f1 = prf(tp, fp, fn)
    exact = sum(gold1[i] == pred[i] for i in ids) / len(ids)

    Path(args.outdir).mkdir(parents=True, exist_ok=True)
    with open(Path(args.outdir) / "metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    freq = [{"category": c, "gold_count": sum(c in gold1[i] for i in ids), "tool_count": sum(c in pred[i] for i in ids)}
            for c in CATEGORIES]
    with open(Path(args.outdir) / "frequency.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["category", "gold_count", "tool_count"])
        w.writeheader()
        w.writerows(freq)

    print(f"Submissions evaluated: {len(ids)}  (with an error by gold labels: {sum(g_any)})")
    print(f"{'category':16}{'support':>8}{'prec':>8}{'recall':>8}{'F1':>8}{'kappa':>8}")
    for r in rows:
        print(f"{r['category']:16}{r['support']:>8}{r['precision']:>8}{r['recall']:>8}{r['f1']:>8}{r['kappa_tool_vs_A1']:>8}")
    print(f"\nAny-error detection: precision={fmt(pr)} recall={fmt(rc)} F1={fmt(f1)}")
    print(f"Exact label-set agreement: {exact:.3f}")
    if gold2 is not None:
        print("Inter-annotator kappa (A1 vs A2) per category is in metrics.csv")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        xs = range(len(CATEGORIES))
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar([x - 0.2 for x in xs], [r["gold_count"] for r in freq], width=0.4, label="gold labels")
        ax.bar([x + 0.2 for x in xs], [r["tool_count"] for r in freq], width=0.4, label="tool labels")
        ax.set_xticks(list(xs))
        ax.set_xticklabels(CATEGORIES, rotation=30, ha="right")
        ax.set_ylabel("submissions")
        ax.set_title("Error categories: gold vs tool")
        ax.legend()
        fig.tight_layout()
        fig.savefig(Path(args.outdir) / "frequency.png", dpi=150)
    except ImportError:
        print("matplotlib not installed; skipped chart")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
