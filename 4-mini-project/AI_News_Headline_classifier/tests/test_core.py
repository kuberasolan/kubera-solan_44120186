"""Offline tests (no API key, no network). Run:  python -m unittest tests.test_core -v

The LLM is replaced by a fake client so we can test validation, de-duplication,
pandas counts and the brief-verification logic deterministically.
"""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import core  # noqa: E402


class FakeClient:
    """Mimics groq.Groq().chat.completions.create(...) and returns canned JSON."""

    def __init__(self, payloads):
        self._payloads = list(payloads)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        content = self._payloads.pop(0)
        if not isinstance(content, str):
            content = json.dumps(content)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def small_df():
    return core.validate_dataframe(pd.DataFrame({
        "headline_id": ["a1", "a2", "a3"],
        "published_at": ["2026-12-07 06:00", "2026-12-07 07:00", "2026-12-07 08:00"],
        "source": ["Daily Ledger", "Metro Wire", "The Courier"],
        "headline": ["Northbridge retailer reports 12% rise in quarterly sales",
                     "Northbridge quarterly sales up 9%, analysts note slower growth",
                     "Rovers beat United 2-1 in league opener"],
        "snippet": ["Online orders drove the increase.", "Growth slowed versus last quarter.",
                    "Rovers scored in the 78th minute."],
    }))


class TestDataHandling(unittest.TestCase):
    def test_01_sample_csv_valid(self):
        raw = pd.read_csv(ROOT / "data" / "headlines.csv")
        df = core.validate_dataframe(raw)
        unique, removed = core.dedupe(df)
        self.assertGreaterEqual(len(raw), 120)
        self.assertGreaterEqual(len(unique), 120)
        self.assertEqual(list(raw.columns), core.REQUIRED_COLUMNS)
        self.assertTrue(raw["headline_id"].is_unique)

    def test_02_missing_column_error(self):
        bad = pd.DataFrame({"headline": ["x"], "source": ["y"]})
        with self.assertRaises(core.DataError) as ctx:
            core.validate_dataframe(bad)
        self.assertIn("headline_id", str(ctx.exception))

    def test_03_empty_file_error(self):
        with self.assertRaises(core.DataError):
            core.validate_dataframe(pd.DataFrame(columns=core.REQUIRED_COLUMNS))

    def test_04_duplicates_removed(self):
        raw = pd.read_csv(ROOT / "data" / "headlines.csv")
        unique, removed = core.dedupe(core.validate_dataframe(raw))
        self.assertEqual(removed, 7)  # 7 duplicates were planted in the sample file
        self.assertEqual(len(unique), len(raw) - 7)

    def test_05_category_counts_by_pandas(self):
        df = pd.DataFrame({"category": ["Tech", "Tech", "Sports", "Other"]})
        counts = core.category_counts(df)
        self.assertEqual(int(counts["Tech"]), 2)
        self.assertEqual(int(counts["Politics"]), 0)
        self.assertEqual(int(counts.sum()), 4)
        self.assertEqual(list(counts.index), core.CATEGORIES)


class TestClassification(unittest.TestCase):
    def test_06_invalid_category_and_missing_id_handled(self):
        df = small_df()
        client = FakeClient([{"results": [
            {"headline_id": "a1", "category": "business", "clickbait": False, "clickbait_reason": "", "satire": False},
            {"headline_id": "a2", "category": "Finance", "clickbait": "true", "clickbait_reason": "", "satire": False},
            # a3 intentionally missing
        ]}])
        cls, warns = core.classify_headlines(client, df)
        by = cls.set_index("headline_id")
        self.assertEqual(by.at["a1", "category"], "Business")   # case-normalised
        self.assertEqual(by.at["a2", "category"], "Other")      # invalid -> Other
        self.assertTrue(bool(by.at["a2", "clickbait"]))
        self.assertTrue(by.at["a2", "clickbait_reason"])         # filled in when missing
        self.assertEqual(by.at["a3", "category"], "Other")      # missing -> Other
        self.assertEqual(len(warns), 2)

    def test_07_invalid_json_gives_clear_error(self):
        client = FakeClient(["not json", "still not json"])
        with self.assertRaises(core.AIError) as ctx:
            core.classify_headlines(client, small_df())
        self.assertIn("invalid JSON", str(ctx.exception))


class TestBriefVerification(unittest.TestCase):
    def setUp(self):
        self.df = small_df()

    def test_08_unknown_or_missing_ids_rejected(self):
        res = core.verify_brief([
            {"text": "Northbridge reported a 12% rise in quarterly sales.", "headline_ids": ["a1"]},
            {"text": "Rovers beat United.", "headline_ids": ["zzz"]},
            {"text": "Something with no source.", "headline_ids": []},
        ], self.df)
        self.assertEqual(len(res["sentences"]), 1)
        self.assertEqual(len(res["rejected"]), 2)
        self.assertEqual(res["sentences"][0]["status"], "ok")

    def test_09_number_not_in_source_flagged(self):
        res = core.verify_brief([
            {"text": "Northbridge reported a 15% rise in quarterly sales.", "headline_ids": ["a1"]},
        ], self.df)
        s = res["sentences"][0]
        self.assertEqual(s["status"], "warning")
        self.assertTrue(any("15" in i for i in s["issues"]))

    def test_10_opinion_wording_flagged(self):
        res = core.verify_brief([
            {"text": "Rovers delivered a shocking win over United 2-1.", "headline_ids": ["a3"]},
        ], self.df)
        self.assertEqual(res["sentences"][0]["status"], "warning")
        self.assertTrue(any("shocking" in i for i in res["sentences"][0]["issues"]))

    def test_11_brief_capped_at_200_words(self):
        long_sentence = "Rovers beat United 2-1 in the league opener " + "and " * 80
        res = core.verify_brief([
            {"text": long_sentence.strip(), "headline_ids": ["a3"]},
            {"text": long_sentence.strip(), "headline_ids": ["a3"]},
            {"text": long_sentence.strip(), "headline_ids": ["a3"]},
        ], self.df)
        self.assertLessEqual(res["word_count"], core.MAX_BRIEF_WORDS)
        self.assertTrue(res["trimmed"])

    def test_12_satire_excluded_from_brief_input(self):
        df = self.df.copy()
        df["category"] = "Other"
        df["clickbait"] = False
        df["clickbait_reason"] = ""
        df["satire"] = [False, True, False]
        seen = {}

        def create(**kwargs):
            seen["user"] = kwargs["messages"][1]["content"]
            body = {"sentences": [{"text": "Rovers beat United 2-1 in the league opener.", "headline_ids": ["a3"]}]}
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(body)))])

        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        core.generate_brief(client, df)
        self.assertNotIn('"a2"', seen["user"])  # satire row never sent to the LLM
        self.assertIn('"a1"', seen["user"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
