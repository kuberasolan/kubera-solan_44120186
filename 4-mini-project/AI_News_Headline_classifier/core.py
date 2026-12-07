"""Core logic for the News Headline Categorizer & Daily Brief (AI-57).

Everything that is NOT the UI lives here so it can be unit-tested without
Streamlit or a network connection. Counts / totals / filters are always
computed with pandas, never by the LLM.
"""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path

import pandas as pd

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
REQUIRED_COLUMNS = ["headline_id", "published_at", "source", "headline", "snippet"]
CATEGORIES = ["Politics", "Business", "Tech", "Sports", "Science", "Entertainment", "Other"]

# llama-3.3-70b-versatile was retired by Groq on 16 Aug 2026, so the default is
# openai/gpt-oss-120b. Override with the GROQ_MODEL env var / secret if Groq
# changes its lineup again (see https://console.groq.com/docs/models).
DEFAULT_MODEL = "openai/gpt-oss-120b"
MODEL = os.getenv("GROQ_MODEL", DEFAULT_MODEL)

PROMPT_DIR = Path(__file__).parent / "prompts"
BATCH_SIZE = 30          # headlines per classification call
MAX_BRIEF_ROWS = 150     # max headlines sent to the brief prompt
MAX_BRIEF_WORDS = 200    # spec: "up to 200 words"
MIN_SUPPORT_RATIO = 0.4  # share of a sentence's content words found in cited text

OPINION_TERMS = [
    "shocking", "outrageous", "disastrous", "brilliant", "terrible", "amazing",
    "stunning", "stunned", "slams", "blasts", "embarrassing", "incredible",
    "unbelievable", "heroic", "disgraceful", "reckless", "worrying", "alarming",
    "dramatic", "best", "worst", "failure", "triumph", "controversial",
    "must", "should", "unfortunately", "fortunately", "clearly", "obviously",
]


class DataError(Exception):
    """Problem with the uploaded CSV (shown to the user as-is)."""


class AIError(Exception):
    """Problem calling or parsing the LLM (shown to the user as-is)."""


# --------------------------------------------------------------------------
# Groq exceptions (imported lazily so tests run without the groq package)
# --------------------------------------------------------------------------
try:  # pragma: no cover - depends on environment
    import groq as _groq

    _AUTH, _RATE, _CONN, _STATUS = (
        _groq.AuthenticationError,
        _groq.RateLimitError,
        _groq.APIConnectionError,
        _groq.APIStatusError,
    )
except ImportError:  # pragma: no cover
    class _Never(Exception):
        pass

    _AUTH = _RATE = _CONN = _STATUS = _Never


def get_client(api_key: str):
    """Create a Groq client. The LLM is only ever called through Groq."""
    from groq import Groq

    return Groq(api_key=api_key)


# --------------------------------------------------------------------------
# Data handling (pandas only)
# --------------------------------------------------------------------------
def validate_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Check required columns / empty file and return a cleaned copy."""
    if df is None or df.empty:
        raise DataError("The file is empty. Please upload a CSV that contains headline rows.")

    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataError(
            "Wrong file: missing required column(s): "
            + ", ".join(missing)
            + ". Expected columns: "
            + ", ".join(REQUIRED_COLUMNS)
            + "."
        )

    df = df[REQUIRED_COLUMNS]
    df["headline"] = df["headline"].fillna("").astype(str).str.strip()
    df = df[df["headline"] != ""]
    if df.empty:
        raise DataError("The file has no usable headlines (the 'headline' column is blank).")

    df["headline_id"] = df["headline_id"].astype(str).str.strip()
    df["source"] = df["source"].fillna("Unknown").astype(str).str.strip()
    df["snippet"] = df["snippet"].fillna("").astype(str).str.strip()
    df["published_at"] = pd.to_datetime(df["published_at"], errors="coerce")

    if df["headline_id"].duplicated().any():
        raise DataError("'headline_id' values must be unique, but duplicates were found.")
    return df.reset_index(drop=True)


def _normalise_headline(series: pd.Series) -> pd.Series:
    return (
        series.str.lower()
        .str.replace(r"[^\w\s]", "", regex=True)
        .str.split()
        .str.join(" ")
    )


def dedupe(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop duplicate headlines (ignoring case, punctuation, extra spaces)."""
    key = _normalise_headline(df["headline"])
    unique = df[~key.duplicated(keep="first")].reset_index(drop=True)
    return unique, len(df) - len(unique)


def category_counts(df: pd.DataFrame) -> pd.Series:
    """Headline count per category, computed with pandas (always all 7 categories)."""
    return df["category"].value_counts().reindex(CATEGORIES, fill_value=0)


# --------------------------------------------------------------------------
# Prompts + LLM plumbing
# --------------------------------------------------------------------------
def load_prompt(name: str) -> tuple[str, str]:
    """Return (system, user_template) from prompts/<name>. Split on '---USER---'."""
    text = (PROMPT_DIR / name).read_text(encoding="utf-8")
    system, _, user = text.partition("---USER---")
    return system.strip(), user.strip()


def call_json(client, system: str, user: str, temperature: float = 0.0,
              model: str | None = None, retries: int = 1) -> dict:
    """Call Groq in JSON mode, translate API errors into AIError, retry once on bad JSON."""
    model = model or MODEL
    last_problem = "an unreadable answer"
    for _ in range(retries + 1):
        kwargs = dict(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=temperature,
            response_format={"type": "json_object"},
        )
        if "gpt-oss" in model:
            kwargs["extra_body"] = {"reasoning_effort": "low"}
        try:
            resp = client.chat.completions.create(**kwargs)
        except _AUTH:
            raise AIError("Groq rejected the API key. Check GROQ_API_KEY in your secrets / .env.")
        except _RATE:
            raise AIError("Groq rate limit reached. Wait a minute and try again.")
        except _CONN:
            raise AIError("Could not reach the Groq API. Check your internet connection.")
        except _STATUS as e:
            raise AIError(f"Groq API error ({getattr(e, 'status_code', '?')}): {e}")

        content = (resp.choices[0].message.content or "").strip()
        if not content:
            last_problem = "an empty answer"
            continue
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            last_problem = "invalid JSON"
            continue
        if not isinstance(data, dict):
            last_problem = "JSON in an unexpected shape"
            continue
        return data
    raise AIError(f"The model returned {last_problem} twice. Please try again.")


def _to_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1"}


# --------------------------------------------------------------------------
# Feature 1 + 3: categorise (and flag clickbait / satire)
# --------------------------------------------------------------------------
def classify_headlines(client, df: pd.DataFrame, progress_cb=None,
                       model: str | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Categorise headlines in batches. Only id / headline / snippet are sent."""
    system, user_tpl = load_prompt("classify.txt")
    warnings: list[str] = []
    rows: list[dict] = []
    n_batches = max(1, math.ceil(len(df) / BATCH_SIZE))
    lookup = {c.lower(): c for c in CATEGORIES}

    for b in range(n_batches):
        batch = df.iloc[b * BATCH_SIZE:(b + 1) * BATCH_SIZE]
        payload = batch[["headline_id", "headline", "snippet"]].to_dict("records")
        user = user_tpl.replace("{{HEADLINES_JSON}}", json.dumps(payload, ensure_ascii=False))
        data = call_json(client, system, user, temperature=0.0, model=model)

        items = data.get("results")
        if not isinstance(items, list):
            raise AIError("The model's categorisation answer was not in the expected format.")

        batch_ids = list(batch["headline_id"])
        by_id: dict[str, dict] = {}
        for item in items:
            if isinstance(item, dict):
                hid = str(item.get("headline_id", "")).strip()
                if hid in batch_ids and hid not in by_id:
                    by_id[hid] = item

        for hid in batch_ids:
            item = by_id.get(hid)
            if item is None:
                warnings.append(f"No AI result for headline {hid}; it was labelled 'Other'.")
                rows.append(dict(headline_id=hid, category="Other", clickbait=False,
                                 clickbait_reason="", satire=False, ai_valid=False))
                continue
            raw_cat = str(item.get("category", "")).strip()
            category = lookup.get(raw_cat.lower())
            valid = category is not None
            if not valid:
                warnings.append(f"Headline {hid}: invalid category '{raw_cat}'; labelled 'Other'.")
                category = "Other"
            clickbait = _to_bool(item.get("clickbait", False))
            reason = str(item.get("clickbait_reason", "") or "").strip()
            if clickbait and not reason:
                reason = "No explanation returned by the model."
            rows.append(dict(headline_id=hid, category=category, clickbait=clickbait,
                             clickbait_reason=reason if clickbait else "",
                             satire=_to_bool(item.get("satire", False)), ai_valid=valid))
        if progress_cb:
            progress_cb((b + 1) / n_batches)

    return pd.DataFrame(rows), warnings


# --------------------------------------------------------------------------
# Feature 2: neutral daily brief with traceable sentences
# --------------------------------------------------------------------------
_STOP = set("""this that with from have were been will would their there about after before into
over under while which where when what said says also than then them they your more most some
such only other these those being does done just very much many""".split())


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def _content_prefixes(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9']+", text.lower())
    return [t[:5] for t in toks if len(t) > 3 and t not in _STOP]


def verify_brief(raw_sentences, source_df: pd.DataFrame) -> dict:
    """Check every brief sentence against the headlines it claims to use.

    Rejected: empty text, no ids, or an id that was not sent to the model.
    Warning:  numbers not found in cited text, low word overlap with cited
              text, or opinion terms. Total length is capped at 200 words.
    """
    if not isinstance(raw_sentences, list) or not raw_sentences:
        raise AIError("The model returned no brief sentences. Please try again.")

    known = source_df.set_index("headline_id")
    accepted: list[dict] = []
    rejected: list[dict] = []

    for item in raw_sentences:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text", "")).strip()
        ids_raw = item.get("headline_ids", [])
        if not isinstance(ids_raw, list):
            ids_raw = [ids_raw]
        ids = [str(i).strip() for i in ids_raw if str(i).strip()]
        issues: list[str] = []

        if not text:
            continue
        if not ids:
            rejected.append(dict(text=text, headline_ids=ids, status="rejected",
                                 issues=["No headline_ids were given for this sentence."]))
            continue
        unknown = [i for i in ids if i not in known.index]
        if unknown:
            rejected.append(dict(text=text, headline_ids=ids, status="rejected",
                                 issues=[f"Cites unknown headline_id(s): {', '.join(unknown)}."]))
            continue

        cited = " ".join(f"{known.at[i, 'headline']} {known.at[i, 'snippet']}" for i in ids)

        unsupported = sorted(_numbers(text) - _numbers(cited))
        if unsupported:
            issues.append(f"Number(s) not found in cited text: {', '.join(unsupported)}.")

        words = _content_prefixes(text)
        if words:
            cited_set = set(_content_prefixes(cited))
            ratio = sum(w in cited_set for w in words) / len(words)
            if ratio < MIN_SUPPORT_RATIO:
                issues.append(f"Weak support: only {ratio:.0%} of key words appear in the cited text.")

        hits = [t for t in OPINION_TERMS if re.search(rf"\b{re.escape(t)}\b", text, re.I)]
        if hits:
            issues.append(f"Possible opinion wording: {', '.join(hits)}.")

        accepted.append(dict(text=text, headline_ids=ids,
                             status="warning" if issues else "ok", issues=issues))

    if not accepted:
        raise AIError("Every brief sentence failed verification (missing or invalid headline_ids). "
                      "Please try again.")

    kept: list[dict] = []
    total = 0
    trimmed = False
    for s in accepted:
        n = len(s["text"].split())
        if total + n > MAX_BRIEF_WORDS:
            trimmed = True
            break
        kept.append(s)
        total += n
    if not kept:  # first sentence alone is too long
        raise AIError("The brief's first sentence exceeded the 200-word limit. Please try again.")

    return dict(sentences=kept, rejected=rejected, word_count=total, trimmed=trimmed)


def generate_brief(client, classified: pd.DataFrame, prompt_file: str = "brief_v2.txt",
                   model: str | None = None) -> dict:
    """Generate and verify the daily brief. Satire is excluded; only needed columns are sent."""
    usable = classified[~classified["satire"]].copy()
    if "published_at" in usable and usable["published_at"].notna().any():
        usable = usable.sort_values("published_at")
    truncated = len(usable) > MAX_BRIEF_ROWS
    usable = usable.head(MAX_BRIEF_ROWS)
    if usable.empty:
        raise AIError("There are no headlines left to summarise (all were flagged as satire).")

    system, user_tpl = load_prompt(prompt_file)
    payload = usable[["headline_id", "source", "category", "headline", "snippet"]].to_dict("records")
    user = user_tpl.replace("{{HEADLINES_JSON}}", json.dumps(payload, ensure_ascii=False))
    data = call_json(client, system, user, temperature=0.2, model=model)
    result = verify_brief(data.get("sentences"), usable)
    result["truncated_input"] = truncated
    result["rows_sent"] = len(usable)
    return result
