# 📰 News Headline Categorizer & Daily Brief (AI-57)

T.I.M.E. Generative AI Placement Training · Mini-project 57
Stack: **Streamlit · Groq API · pandas**

Upload a day's headlines and get (1) a categorised view, (2) clickbait flags with reasons, and
(3) a short, neutral daily brief of up to 200 words in which **every sentence is traceable to the
headline_ids it came from**.

**Live app:** `<paste your Streamlit Community Cloud link here>`

---

## 1. Problem and dataset source

Readers face hundreds of headlines a day. This app sorts them into categories and writes a
two-minute, opinion-free summary that can be checked against its sources.

- File: `data/headlines.csv` — **134 rows (127 unique after de-duplication)**, synthetic.
- Columns: `headline_id, published_at, source, headline, snippet`.
- Every headline is **invented for this exercise** (no real people, organisations or personal data).
  It deliberately includes 7 duplicate/near-duplicate rows, 3 pairs reporting the same event with
  different details, 12 clickbait-style headlines and 7 satire headlines.
- `data/ground_truth.csv` holds the expected category / clickbait / satire label for every row so
  accuracy can be measured. `data/make_sample_data.py` regenerates both files.

## 2. AI workflow and prompts

```
CSV upload ─► validate columns / empty file ─► drop duplicate headlines (pandas)
        │
        ├─► classify.txt  (batches of 30; sends only headline_id, headline, snippet)
        │      → category + clickbait (+reason) + satire flag, validated in Python
        │
        ├─► satire rows removed (pandas), remaining rows sent to brief prompt
        │      (headline_id, source, category, headline, snippet only; max 150 rows)
        │
        └─► brief_v2.txt → sentences [{text, headline_ids}] → verified in Python:
               • unknown / missing headline_ids → sentence rejected
               • numbers not present in cited text → warning
               • low word overlap with cited text → warning
               • opinion words (e.g. "shocking", "slams") → warning
               • total length capped at 200 words
```

All prompts are in [`prompts/`](prompts/):

| File | Purpose |
|------|---------|
| `classify.txt` | Category, clickbait + reason, satire flag |
| `brief_v1.txt` | Baseline brief prompt |
| `brief_v2.txt` | Improved brief prompt (the ONE prompt change, see §5) |

**What pandas does (never the LLM):** schema validation, duplicate removal, category counts, the
chart, all filters, satire exclusion, row selection for prompts, word counts.

## 3. Model

Default: **`openai/gpt-oss-120b`** on Groq (JSON mode, `reasoning_effort=low`).
`llama-3.3-70b-versatile` was retired by Groq on 16 Aug 2026, so it is not used. Change the model with
the `GROQ_MODEL` secret / env var; check <https://console.groq.com/docs/models> for what is currently available.

## 4. Test results

See **[`test-log.md`](test-log.md)** — 12 offline tests (pass/fail from the real run) and the live
tests / accuracy numbers recorded from `tests/eval_live.py`.

```bash
python -m unittest tests.test_core -v     # offline, no API key needed
python tests/eval_live.py                 # live, needs GROQ_API_KEY
```

## 5. Improvement and re-test

**One prompt change:** `brief_v1` → `brief_v2` adds two rules: copy numbers exactly, and when two
headlines report the same event with different details, attribute each to its source
("According to A … according to B …") and cite both headline_ids.

The result of the re-test (did it help or not) is recorded honestly in `test-log.md` §C after you run
`python tests/eval_live.py`. The sidebar selector in the app switches between v1 and v2.

## 6. Responsible AI checks

- **Traceability:** each brief sentence returns its `headline_ids`; the app verifies they exist and shows the cited headlines.
- **Neutrality:** prompt forbids opinion wording; Python scans for opinion terms and flags them.
- **No invented facts:** numbers and key words in each sentence must appear in the cited text, otherwise flagged.
- **Satire** is detected and excluded from the brief.
- **Conflicting reports** are attributed, never merged (v2).
- **No real personal / confidential data** in the sample file.
- Limits: the checks are heuristics — a human should still read the brief.

## 7. Run locally

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then put your key in .env   (never commit it)
streamlit run app.py
```

Tick **Use the bundled sample CSV** in the sidebar to run end-to-end on `data/headlines.csv`.

## 8. Deploy (Streamlit Community Cloud)

1. Push this folder to a GitHub repo (`.env` and `secrets.toml` are git-ignored).
2. On <https://share.streamlit.io> create an app → main file `app.py`.
3. App → **Settings → Secrets**, add: `GROQ_API_KEY = "..."`
4. Open the app, tick the sample CSV box, press **Categorise & write daily brief**, and paste the link at the top of this README.

## Project structure

```
app.py              Streamlit UI
core.py             validation, de-dupe, Groq calls, brief verification
requirements.txt
.env.example        no secrets
.streamlit/secrets.toml.example
data/               headlines.csv, ground_truth.csv, make_sample_data.py
prompts/            classify.txt, brief_v1.txt, brief_v2.txt
tests/              test_core.py (offline), eval_live.py (needs API key)
test-log.md
```
