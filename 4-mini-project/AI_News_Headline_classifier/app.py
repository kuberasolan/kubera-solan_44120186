"""AI-57 · News Headline Categorizer & Daily Brief (Streamlit + Groq + pandas)."""
import hashlib
import io
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import core

load_dotenv()
SAMPLE_PATH = Path(__file__).parent / "data" / "headlines.csv"

st.set_page_config(page_title="News Headline Categorizer & Daily Brief", page_icon="📰", layout="wide")


def get_secret(name: str) -> str | None:
    """Read a value from st.secrets first, then from the environment / .env."""
    try:
        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:  # no secrets file configured
        pass
    return os.getenv(name)


API_KEY = get_secret("GROQ_API_KEY")
MODEL = get_secret("GROQ_MODEL") or core.DEFAULT_MODEL

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Settings")
    use_sample = st.checkbox("Use the bundled sample CSV", value=False)
    prompt_version = st.selectbox(
        "Brief prompt version",
        ["v2 (conflict-aware)", "v1 (baseline)"],
        help="v1 is the original prompt; v2 adds rules for conflicting reports of one event.",
    )
    prompt_file = "brief_v2.txt" if prompt_version.startswith("v2") else "brief_v1.txt"
    st.caption(f"Model: `{MODEL}`")
    st.caption("API key: " + ("✅ found" if API_KEY else "❌ not set"))

st.title("📰 News Headline Categorizer & Daily Brief")
st.write("Upload a day's headlines to get a categorised view, clickbait flags and a short, neutral daily brief "
         "where every sentence is traceable to its source headlines.")

# ------------------------------------------------------------------ upload
uploaded = st.file_uploader("Upload headlines.csv", type=["csv"])
if uploaded is None and not use_sample:
    st.info("Upload a CSV with columns: " + ", ".join(core.REQUIRED_COLUMNS)
            + " — or tick **Use the bundled sample CSV** in the sidebar.")
    st.stop()

try:
    source = io.BytesIO(uploaded.getvalue()) if uploaded is not None else SAMPLE_PATH
    raw = pd.read_csv(source)
except pd.errors.EmptyDataError:
    st.error("The file is empty. Please upload a CSV that contains headline rows.")
    st.stop()
except Exception as exc:  # unreadable / not a CSV
    st.error(f"Could not read the file as a CSV: {exc}")
    st.stop()

try:
    df = core.validate_dataframe(raw)
except core.DataError as exc:
    st.error(str(exc))
    st.stop()

st.subheader("1 · Data preview")
st.dataframe(df.head(50), width="stretch", hide_index=True)

df_unique, n_removed = core.dedupe(df)
c1, c2, c3 = st.columns(3)
c1.metric("Rows in file", len(df))
c2.metric("Duplicates removed", n_removed)
c3.metric("Headlines to categorise", len(df_unique))
if len(df_unique) < 120:
    st.warning("The assignment dataset should have at least 120 rows; this file has fewer unique headlines.")

# ------------------------------------------------------------------ run AI
data_key = hashlib.md5(pd.util.hash_pandas_object(df_unique, index=False).values.tobytes()).hexdigest()
if st.session_state.get("data_key") != data_key:
    st.session_state.clear()
    st.session_state["data_key"] = data_key

if st.button("Categorise & write daily brief", type="primary"):
    if not API_KEY:
        st.error("GROQ_API_KEY is not set. Add it to `.streamlit/secrets.toml` (or the app's Secrets on "
                 "Streamlit Cloud), or to a local `.env` file.")
    else:
        try:
            client = core.get_client(API_KEY)
            bar = st.progress(0.0, text="Categorising headlines…")
            cls, warns = core.classify_headlines(client, df_unique, progress_cb=lambda p: bar.progress(p), model=MODEL)
            classified = df_unique.merge(cls, on="headline_id", how="left")
            bar.progress(1.0, text="Writing the daily brief…")
            with st.spinner("Writing the daily brief…"):
                brief = core.generate_brief(client, classified, prompt_file=prompt_file, model=MODEL)
            bar.empty()
            st.session_state.update(classified=classified, brief=brief, warns=warns,
                                    brief_prompt=prompt_version)
        except core.AIError as exc:
            st.error(str(exc))
        except Exception as exc:  # last-resort guard so the UI never shows a traceback
            st.error(f"Something unexpected went wrong: {exc}")

if "classified" not in st.session_state:
    st.stop()

classified: pd.DataFrame = st.session_state["classified"]
brief: dict = st.session_state["brief"]
warns: list = st.session_state["warns"]

if classified.empty:
    st.warning("No results to show.")
    st.stop()

tab_cat, tab_brief, tab_click, tab_checks = st.tabs(
    ["📊 Categories", "📝 Daily brief", "🎣 Clickbait", "🛡️ AI checks"])

# ------------------------------------------------------------------ categories
with tab_cat:
    counts = core.category_counts(classified)  # pandas, not the LLM
    st.subheader("Headlines per category")
    st.bar_chart(counts)

    st.subheader("Filtered headline list")
    f1, f2, f3 = st.columns(3)
    cats = f1.multiselect("Category", core.CATEGORIES, default=core.CATEGORIES)
    sources = f2.multiselect("Source", sorted(classified["source"].unique()))
    query = f3.text_input("Search headline text")
    only_click = st.checkbox("Clickbait only")
    only_sat = st.checkbox("Satire only")

    view = classified[classified["category"].isin(cats)]
    if sources:
        view = view[view["source"].isin(sources)]
    if query:
        view = view[view["headline"].str.contains(query, case=False, na=False)]
    if only_click:
        view = view[view["clickbait"]]
    if only_sat:
        view = view[view["satire"]]

    st.caption(f"Showing {len(view)} of {len(classified)} headlines")
    if view.empty:
        st.info("No headlines match these filters.")
    else:
        st.dataframe(view[["headline_id", "category", "headline", "source", "published_at", "clickbait", "satire"]],
                     width="stretch", hide_index=True)
    st.download_button("Download categorised CSV", classified.to_csv(index=False).encode("utf-8"),
                       file_name="headlines_categorised.csv", mime="text/csv")

# ------------------------------------------------------------------ brief
with tab_brief:
    st.subheader("Daily brief")
    with st.container(border=True):
        for s in brief["sentences"]:
            icon = "✅" if s["status"] == "ok" else "⚠️"
            st.markdown(f"{icon} {s['text']}")
            st.caption("Source headline_ids: " + ", ".join(s["headline_ids"]))
            if s["issues"]:
                st.caption("⚠️ " + " ".join(s["issues"]))
    st.caption(f"{brief['word_count']} words · prompt {st.session_state.get('brief_prompt', '')} · "
               f"{brief['rows_sent']} headlines sent (satire excluded)")
    if brief["trimmed"]:
        st.warning("The model's brief was longer than 200 words, so the last sentences were dropped.")
    if brief["truncated_input"]:
        st.warning(f"Only the first {core.MAX_BRIEF_ROWS} headlines were used for the brief.")

    with st.expander("Show the headlines behind each sentence"):
        for i, s in enumerate(brief["sentences"], 1):
            st.markdown(f"**Sentence {i}**")
            st.dataframe(classified[classified["headline_id"].isin(s["headline_ids"])]
                         [["headline_id", "source", "headline", "snippet"]],
                         width="stretch", hide_index=True)

# ------------------------------------------------------------------ clickbait
with tab_click:
    st.subheader("Clickbait-style headlines")
    cb = classified[classified["clickbait"]]
    st.metric("Flagged as clickbait", len(cb))
    if cb.empty:
        st.info("No clickbait-style headlines were detected.")
    else:
        st.dataframe(cb[["headline_id", "headline", "source", "clickbait_reason"]],
                     width="stretch", hide_index=True)

# ------------------------------------------------------------------ checks
with tab_checks:
    st.subheader("Responsible-AI checks")
    st.markdown(
        f"- Brief sentences kept: **{len(brief['sentences'])}**, "
        f"with warnings: **{sum(s['status'] == 'warning' for s in brief['sentences'])}**, "
        f"rejected (bad or missing headline_ids): **{len(brief['rejected'])}**\n"
        f"- Satire headlines excluded from the brief: **{int(classified['satire'].sum())}**\n"
        f"- Categorisation issues (invalid / missing AI output): **{len(warns)}**"
    )
    if brief["rejected"]:
        with st.expander("Rejected brief sentences"):
            for r in brief["rejected"]:
                st.markdown(f"- {r['text']}  \n  _{' '.join(r['issues'])}_")
    if warns:
        with st.expander("Categorisation warnings"):
            for w in warns:
                st.markdown(f"- {w}")
