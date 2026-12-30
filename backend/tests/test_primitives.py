import unittest

from app.ingestion.text import MAX_BYTES, chunk_text, extract_text
from app.retrieval.ranking import reciprocal_rank_fusion


class TextTests(unittest.TestCase):
    def test_extract_rejects_invalid_content(self):
        cases = [
            (b"a", "a.pdf"),
            (b"\xff", "a.txt"),
            (b" ", "a.txt"),
            (b"a\0", "a.txt"),
            (b"a" * (MAX_BYTES + 1), "a.txt"),
        ]
        for data, name in cases:
            with self.subTest(name=name, length=len(data)), self.assertRaises(ValueError):
                extract_text(data, name)

    def test_chunks_preserve_unicode_offsets(self):
        text = "abédefghi"
        chunks = chunk_text(text, size=4, overlap=1)
        self.assertEqual([(c.start, c.end) for c in chunks], [(0, 4), (3, 7), (6, 9)])
        for chunk in chunks:
            self.assertEqual(chunk.text, text[chunk.start : chunk.end])

    def test_invalid_overlap(self):
        with self.assertRaises(ValueError):
            chunk_text("abc", 3, 3)


class RankingTests(unittest.TestCase):
    def test_fusion_deduplicates_and_rewards_shared_results(self):
        ranking = reciprocal_rank_fusion([["a", "a", "b"], ["b", "c"]], k=1)
        scores = dict(ranking)
        self.assertAlmostEqual(scores["a"], 1 / 2)
        self.assertAlmostEqual(scores["b"], 1 / 4 + 1 / 2)
        self.assertEqual(ranking[0][0], "b")

    def test_ties_and_invalid_k(self):
        self.assertEqual([x[0] for x in reciprocal_rank_fusion([["z"], ["a"]])], ["a", "z"])
        with self.assertRaises(ValueError):
            reciprocal_rank_fusion([], 0)
