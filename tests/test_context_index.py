import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.context_index import (
    ContextIndex,
    _build_chunks,
    _build_semantic_chunks,
    _flatten_context,
    _tokenize,
    build_context_index,
)


class ContextIndexTests(unittest.TestCase):
    def test_search_ranks_relevant_chunk_first(self):
        index = ContextIndex([
            "projects.notelink: Secure upload workflow with malware scanning",
            "experience.infotect: IT operations and ticket coordination",
        ])

        hits = index.search("How does the malware scanning upload workflow work?", top_k=2)

        self.assertTrue(hits)
        self.assertIn("malware scanning", hits[0].text)
        self.assertGreater(hits[0].score, 0)

    def test_search_handles_empty_queries(self):
        index = ContextIndex(["projects.ava: Retrieval-grounded assistant"])

        self.assertEqual(index.search(""), [])
        self.assertEqual(index.search("   "), [])

    def test_search_respects_top_k(self):
        index = ContextIndex([
            "python backend APIs",
            "python retrieval service",
            "python automation",
        ])

        self.assertEqual(len(index.search("python", top_k=2)), 2)

    def test_build_chunks_keeps_all_source_lines(self):
        lines = ["alpha", "beta", "gamma"]
        chunks = _build_chunks(lines, target_chars=10, overlap_lines=1)

        self.assertTrue(chunks)
        self.assertIn("alpha", "\n".join(chunks))
        self.assertIn("gamma", "\n".join(chunks))

    def test_build_context_index_from_json(self):
        payload = {
            "projects": {"ava": "FastAPI assistant with BM25 retrieval"},
            "skills": ["Python", "React"],
        }
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "context.json"
            path.write_text(json.dumps(payload), encoding="utf-8")

            index = build_context_index(path)
            hits = index.search("BM25 retrieval")

        self.assertTrue(hits)
        self.assertIn("BM25 retrieval", hits[0].text)

    def test_flatten_context_includes_paths(self):
        lines = list(_flatten_context({"skills": ["Python"]}))

        self.assertEqual(lines, ["skills[0]: Python"])

    def test_semantic_chunks_keep_project_name_with_highlights(self):
        chunks = _build_semantic_chunks({
            "projects": [
                {
                    "name": "Ava AI Assistant",
                    "highlights": ["Uses BM25-style retrieval", "Includes six tests"],
                },
                {
                    "name": "BuddyBot",
                    "highlights": ["Includes 11 tests"],
                },
            ]
        })

        ava_chunk = next(chunk for chunk in chunks if "Ava AI Assistant" in chunk)
        self.assertIn("BM25-style retrieval", ava_chunk)
        self.assertIn("six tests", ava_chunk)
        self.assertNotIn("BuddyBot", ava_chunk)

    def test_tokenize_adds_compound_and_singular_variants(self):
        tokens = _tokenize("LinkedIn.com grounds tests")

        self.assertIn("linkedin.com", tokens)
        self.assertIn("linkedin", tokens)
        self.assertIn("ground", tokens)
        self.assertIn("test", tokens)


if __name__ == "__main__":
    unittest.main()
