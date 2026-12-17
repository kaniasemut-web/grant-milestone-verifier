"""Boundary tests: verdict is derived from the normalized score.

Run with: python -m unittest discover -s tests -v
The genlayer module is stubbed so the pure normalization helpers can be
tested outside GenVM.
"""

import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path


def _load_contract():
    genlayer = types.ModuleType("genlayer")

    class _Public:
        def _decorator(self, fn=None, **kwargs):
            if fn is None:
                return lambda f: f
            return fn

        write = _decorator
        view = _decorator

    class _Contract:
        pass

    class _VM:
        class UserError(Exception):
            pass

    gl = types.SimpleNamespace(
        Contract=_Contract,
        public=_Public(),
        vm=_VM,
        message=types.SimpleNamespace(sender_address="0x0"),
        nondet=types.SimpleNamespace(),
        eq_principle=types.SimpleNamespace(),
    )
    genlayer.gl = gl
    genlayer.Address = str
    genlayer.TreeMap = dict
    genlayer.u256 = int
    genlayer.allow_storage = lambda cls: cls
    genlayer.__all__ = ["gl", "Address", "TreeMap", "u256", "allow_storage"]
    sys.modules["genlayer"] = genlayer

    path = Path(__file__).resolve().parents[1] / "contracts" / "grant_milestone_verifier.py"
    spec = importlib.util.spec_from_file_location("grant_milestone_verifier", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


contract = _load_contract()


class VerdictBoundaryTest(unittest.TestCase):
    def test_79_needs_work_80_approved(self):
        self.assertEqual(contract._verdict_for_score(79), "needs_work")
        self.assertEqual(contract._verdict_for_score(80), "approved")
        self.assertNotEqual(
            contract._verdict_for_score(79), contract._verdict_for_score(80)
        )

    def test_49_rejected_50_needs_work(self):
        self.assertEqual(contract._verdict_for_score(49), "rejected")
        self.assertEqual(contract._verdict_for_score(50), "needs_work")

    def test_canonical_ignores_model_verdict_label(self):
        # Steward case: both models label it needs_work, but the scores
        # derive different verdicts, so comparison must not accept them
        # as equivalent.
        at_79 = json.loads(
            contract._canonical_evaluation(
                '{"score": 79, "verdict": "needs_work", "reasoning": "one criterion missing"}'
            )
        )
        at_80 = json.loads(
            contract._canonical_evaluation(
                '{"score": 80, "verdict": "needs_work", "reasoning": "one criterion missing"}'
            )
        )
        self.assertEqual(at_79["verdict"], "needs_work")
        self.assertEqual(at_80["verdict"], "approved")
        self.assertNotEqual(at_79["verdict"], at_80["verdict"])

    def test_score_is_normalized_before_deriving_verdict(self):
        self.assertEqual(contract._normalized_score(-5), 0)
        self.assertEqual(contract._normalized_score(105), 100)
        clamped = json.loads(
            contract._canonical_evaluation('{"score": 105, "reasoning": "x"}')
        )
        self.assertEqual(clamped["score"], 100)
        self.assertEqual(clamped["verdict"], "approved")


if __name__ == "__main__":
    unittest.main()
