import unittest

import role_specialists


class RoleSpecialistTests(unittest.TestCase):
    def test_catalog_builds_profiles_for_all_rows(self):
        summary = role_specialists.summary()
        self.assertEqual(summary["catalog_rows"], 1000)
        self.assertEqual(summary["specialist_profiles"], 1000)
        self.assertGreater(summary["unique_titles"], 900)

    def test_profile_contains_role_skills_and_safety_instructions(self):
        result = role_specialists.specialist_prompt(
            "Build a RAG retrieval augmented generation pipeline using vector search and embeddings"
        )
        self.assertIsNotNone(result)
        self.assertTrue(result["profile"]["title"])
        self.assertIn("Relevant listed skills", result["prompt"])
        self.assertIn("Do not claim qualifications", result["prompt"])

    def test_no_match_for_unrelated_text(self):
        self.assertIsNone(role_specialists.match("zzqv blorpt nonsense 93827"))


if __name__ == "__main__":
    unittest.main()
