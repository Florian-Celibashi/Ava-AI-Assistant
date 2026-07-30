from pathlib import Path
import unittest

from backend.context_index import build_context_index
from scripts.evaluate_retrieval import evaluate_cases, load_cases


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class RetrievalEvaluationTests(unittest.TestCase):
    def test_retrieval_benchmark_meets_quality_bar(self):
        index = build_context_index(REPOSITORY_ROOT / "backend" / "context.json")
        cases = load_cases(REPOSITORY_ROOT / "tests" / "retrieval_cases.json")

        results, metrics = evaluate_cases(index, cases, top_k=3)

        misses = [result.case_id for result in results if not result.hit_at_3]
        self.assertGreaterEqual(len(cases), 12)
        self.assertEqual(misses, [])
        self.assertGreaterEqual(metrics["hit_at_1"], 0.75)
        self.assertEqual(metrics["hit_at_3"], 1.0)
        self.assertGreaterEqual(metrics["mean_reciprocal_rank"], 0.85)

    def test_context_uses_verified_current_facts(self):
        context_text = (REPOSITORY_ROOT / "backend" / "context.json").read_text(
            encoding="utf-8"
        )

        self.assertIn('"gpa": "3.6"', context_text)
        self.assertIn('"company": "Mercor"', context_text)
        self.assertIn('"role": "Judging Lead"', context_text)
        self.assertIn("2,474 completed games", context_text)
        self.assertIn("florians-resume.vercel.app/resume.pdf", context_text)
        self.assertIn("without employer sponsorship", context_text)
        self.assertNotIn("uploader-level ownership", context_text)
        self.assertNotIn('"gpa": "3.61"', context_text)
        self.assertNotIn('"gpa": "3.64"', context_text)


if __name__ == "__main__":
    unittest.main()
