"""
Unit tests for oracle anti-leakage gate, heuristic, and prompt assembly.
Does not require API keys (no live model calls).
"""
import os
import sys
import unittest

# Allow running as `python tests/test_oracle_gate.py` from FallibleUser/
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from ReqElicitGym.env.prompts import (  # noqa: E402
    _response_suspected_leakage,
    resolve_allowed_requirement_for_oracle,
)
from ReqElicitGym.env.oracle_passive_prompts import ORACLE_PASSIVE_USER  # noqa: E402


class TestResolveAllowedRequirement(unittest.TestCase):
    def test_pre_false_no_id(self):
        pre = {
            "is_relevant_to_implied_requirements": False,
            "relevant_implied_requirements_id": None,
        }
        rem = [{"id": "IR1", "requirement": "hidden A"}]
        a, t, r = resolve_allowed_requirement_for_oracle(pre, rem)
        self.assertIsNone(a)
        self.assertEqual(t, "[NONE]")
        self.assertIsNone(r)

    def test_pre_true_id_in_remaining(self):
        pre = {
            "is_relevant_to_implied_requirements": True,
            "relevant_implied_requirements_id": "IR1",
        }
        rem = [{"id": "IR1", "requirement": "The website background should be white."}]
        a, t, r = resolve_allowed_requirement_for_oracle(pre, rem)
        self.assertEqual(a, "IR1")
        self.assertIn("white", t)
        self.assertIsNotNone(r)

    def test_pre_true_id_not_in_remaining(self):
        pre = {
            "is_relevant_to_implied_requirements": True,
            "relevant_implied_requirements_id": "IR2",
        }
        rem = [{"id": "IR1", "requirement": "something"}]
        a, t, r = resolve_allowed_requirement_for_oracle(pre, rem)
        self.assertIsNone(a)
        self.assertEqual(t, "[NONE]")
        self.assertIsNone(r)


class TestLeakageHeuristic(unittest.TestCase):
    def test_forbidden_all_when_no_allowed(self):
        rem = [
            {"id": "IR1", "requirement": "Search by stock code or company name."},
        ]
        self.assertTrue(
            _response_suspected_leakage(
                "Just let me search by company name for now.",
                None,
                rem,
            )
        )
        self.assertFalse(
            _response_suspected_leakage(
                "I have not really thought about that; keeping it simple is fine.",
                None,
                rem,
            )
        )

    def test_other_requirement_when_one_allowed(self):
        rem = [
            {"id": "IR1", "requirement": "Format A"},
            {
                "id": "IR2",
                "requirement": "Reports must include market trends and financial data.",
            },
        ]
        self.assertTrue(
            _response_suspected_leakage(
                "I want PDF and also market trends in the report.",
                "IR1",
                rem,
            )
        )


class TestLeakageHeuristicCaseCAllowedOnly(unittest.TestCase):
    """Case C: disclosing only ALLOWED text must not be flagged as 'other' leakage."""

    def test_no_false_positive_on_allowed_wording(self):
        rem = [
            {"id": "IR1", "requirement": "The website background should be white."},
            {"id": "IR2", "requirement": "The components must be navy blue."},
        ]
        self.assertFalse(
            _response_suspected_leakage(
                "I'd prefer the website background to be white.",
                "IR1",
                rem,
            )
        )
        self.assertTrue(
            _response_suspected_leakage(
                "I want a white background, and the components should be navy blue.",
                "IR1",
                rem,
            )
        )


class TestPromptAssemblyNoFullList(unittest.TestCase):
    """Assembled user prompt for oracle must not echo full remaining IR list."""

    def test_user_prompt_uses_only_allowed_placeholders(self):
        rem = [
            {"id": "IR1", "requirement": "SECRET_ONE"},
            {"id": "IR2", "requirement": "SECRET_TWO"},
        ]
        s = ORACLE_PASSIVE_USER.format(
            conversation_history="(none)",
            latest_utterance="Q?",
            action_type="probe",
            is_relevant_to_implied_requirements="false",
            allowed_requirement_id="null",
            allowed_requirement_text="[NONE]",
        )
        self.assertIn("[NONE]", s)
        self.assertNotIn("SECRET_ONE", s)
        self.assertNotIn("SECRET_TWO", s)
        self.assertNotIn("Requirement ID: IR1", s)


if __name__ == "__main__":
    unittest.main()
