"""Live evaluation against the Groq API (needs GROQ_API_KEY in .env or the environment).

Run:  python tests/eval_live.py
It prints categorisation accuracy vs data/ground_truth.csv, clickbait / satire
precision-recall, and compares brief prompt v1 vs v2 on the 'same event, different
details' pairs. Copy the printed numbers into test-log.md (do not invent results).
"""
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass
import core  # noqa: E402

key = os.getenv("GROQ_API_KEY")
if not key:
    sys.exit("GROQ_API_KEY is not set (put it in .env or export it).")

client = core.get_client(key)
df, _ = core.dedupe(core.validate_dataframe(pd.read_csv(ROOT / "data" / "headlines.csv")))
truth = pd.read_csv(ROOT / "data" / "ground_truth.csv", dtype={"headline_id": str})

cls, warns = core.classify_headlines(client, df)
m = df.merge(cls, on="headline_id").merge(truth, on="headline_id")
print(f"\nModel: {core.MODEL}   headlines: {len(m)}   AI-output warnings: {len(warns)}")

m["cat_ok"] = m["category"] == m["expected_category"]
print(f"\nCategory accuracy: {m['cat_ok'].mean():.1%} ({int(m['cat_ok'].sum())}/{len(m)})")
print(m.groupby("expected_category")["cat_ok"].mean().round(3).to_string())
print("\nMis-categorised:")
print(m.loc[~m["cat_ok"], ["headline_id", "headline", "expected_category", "category"]].to_string(index=False))


def prf(pred, actual, label):
    tp = int((pred & actual).sum()); fp = int((pred & ~actual).sum()); fn = int((~pred & actual).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    print(f"{label}: precision {p:.2f}  recall {r:.2f}  (tp={tp}, fp={fp}, fn={fn})")


print()
prf(m["clickbait"].astype(bool), m["expected_clickbait"].astype(bool), "Clickbait")
prf(m["satire"].astype(bool), m["expected_satire"].astype(bool), "Satire   ")

classified = df.merge(cls, on="headline_id")
pair = {tag: classified.loc[classified["headline"].str.contains(tag), "headline_id"].tolist()
        for tag in ["Northbridge", "Rovers beat United|United lose 2-1"]}
print("\nSame-event pairs:", pair)

for version in ["brief_v1.txt", "brief_v2.txt"]:
    brief = core.generate_brief(client, classified, prompt_file=version)
    print(f"\n=== {version}: {len(brief['sentences'])} sentences, {brief['word_count']} words, "
          f"{sum(s['status']=='warning' for s in brief['sentences'])} warnings, {len(brief['rejected'])} rejected")
    for s in brief["sentences"]:
        print(f" [{s['status']}] {s['text']}  <- {s['headline_ids']}")
        for issue in s["issues"]:
            print("      !", issue)
    for tag, ids in pair.items():
        both = any(set(ids) <= set(s["headline_ids"]) for s in brief["sentences"])
        print(f" pair '{tag}': one sentence cites both headlines -> {'PASS' if both else 'FAIL'}")
