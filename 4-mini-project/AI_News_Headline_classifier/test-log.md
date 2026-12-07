# Test log — AI-57 News Headline Categorizer & Daily Brief

## A. Offline tests (no API key) — `python -m unittest tests.test_core -v`
Run result: **12 / 12 passed** (the LLM is replaced by a fake client so results are deterministic).

| # | Test input | Expected | Result |
|---|-----------|----------|--------|
| 1 | Bundled `data/headlines.csv` | ≥120 rows, correct columns, unique ids | PASS |
| 2 | CSV missing `headline_id`, `published_at`, `snippet` | Clear error naming missing columns | PASS |
| 3 | Empty CSV (header only) | Clear "file is empty" error | PASS |
| 4 | Sample with 7 planted duplicates (case / punctuation differences) | 7 removed, 127 left | PASS |
| 5 | Category counts for a small frame | pandas counts, all 7 categories present | PASS |
| 6 | AI returns an invalid category, a lower-case category and omits one id | Normalised / set to "Other" + warnings | PASS |
| 7 | AI returns invalid JSON twice | Clear error message, no crash | PASS |
| 8 | Brief sentence cites an unknown id / no id | Sentence rejected | PASS |
| 9 | Brief says "15%" but source says "12%" | Sentence flagged with number warning | PASS |
| 10 | Brief uses the word "shocking" | Sentence flagged as opinion wording | PASS |
| 11 | Brief longer than 200 words | Trimmed to ≤ 200 words | PASS |
| 12 | Satire row in the data | Never sent to the brief prompt | PASS |

## B. Live tests (real Groq API) — fill in after running

Run `python tests/eval_live.py` and (in the deployed app) the UI checks below. Replace each `TODO`.

| # | Test | Expected | Result |
|---|------|----------|--------|
| L1 | Sample CSV end-to-end in the app | Chart, filters, brief and clickbait tab all appear | TODO |
| L2 | Categorisation accuracy on 127 headlines (`ground_truth.csv`) | Report the % and the mis-labelled rows | TODO |
| L3 | Clickbait detection (12 clickbait headlines in sample) | Precision / recall reported | TODO |
| L4 | **Edge case:** Northbridge pair (12% vs 9%) | Brief attributes both, does not merge numbers | TODO |
| L5 | **Edge case:** Rovers/United pair (opposite framing of same match) | Brief reports the 2-1 result neutrally, cites both | TODO |
| L6 | **Edge case:** satire headlines (7 in sample) | Flagged and absent from the brief | TODO |
| L7 | Upload a wrong CSV (e.g. only `name,age`) in the UI | Red error listing missing columns | TODO |
| L8 | Run with no `GROQ_API_KEY` set | Clear "key not set" message | TODO |
| L9 | Run with a wrong API key | "Groq rejected the API key" message | TODO |

Total inputs: 12 offline + 9 live = 21 (assignment requires ≥ 10).

## C. Improvement and re-test (ONE prompt change)

- **Change:** `brief_v1.txt` → `brief_v2.txt`: added (a) copy numbers exactly; (b) attribute conflicting
  reports of one event to each source and cite both headline_ids.
- **Why:** a baseline brief tends to merge two outlets' differing figures into one confident claim.
- **Before (v1):** TODO — paste the `eval_live.py` output for `brief_v1.txt` (pair checks, warnings, rejected).
- **After (v2):** TODO — paste the output for `brief_v2.txt`.
- **Did it help?** TODO — state honestly, including if there was no improvement or a regression.

## D. Responsible-AI check (manual, after a live run)
- [ ] Read the brief aloud: no opinion words, no outside facts, no prediction.
- [ ] Spot-check 3 sentences against their cited headlines (Show the headlines behind each sentence).
- [ ] Confirm no secrets in the repo (`git log -p | grep -i groq_api_key` returns only placeholders).
