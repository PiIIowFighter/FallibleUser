"""
Smoke tests: QA judge prompt must enforce full-IR / anti-inference (no code calls LLM).
"""
import os
import sys
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from ReqElicitGym.env import prompts  # noqa: E402


class TestQAJudgePromptTightening(unittest.TestCase):
    def test_system_contains_anti_inference_section(self):
        s = prompts.QA_JUDGE_PROMPT_SYSTEM
        self.assertIn("Full requirement in Q&A (anti-inference)", s)
        self.assertIn("No inference-only HITs", s)
        self.assertIn("one of those", s.lower())
        self.assertIn("The field **elicited_requirement_ids** must list **only**", s)
        # Turn-1 style mistake from conversation logs: justify by implying
        self.assertIn("implying stock code/name", s.lower())

    def test_user_remember_mentions_exclusion_of_partial(self):
        u = prompts.QA_JUDGE_PROMPT_USER
        self.assertIn("implicature", u.lower())
        self.assertIn("partial", u)
        self.assertIn("elicited_requirement_ids", u)


if __name__ == "__main__":
    unittest.main()
