"""The judge field of evals entries (ga#267)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import entries

SOURCE = "https://arxiv.org/abs/2505.12923"


class JudgeTest(unittest.TestCase):
    def test_valid(self):
        entries.check_judge({"used": False, "source": SOURCE})
        entries.check_judge({"used": True, "models": ["GPT-4o"], "separate_from_players": "yes",
                             "main_score": True, "source": SOURCE})

    def test_rejected(self):
        for bad in ({"used": False}, {"used": "no", "source": SOURCE}, {"used": True, "source": SOURCE},
                    {"used": False, "models": ["GPT-4o"], "source": SOURCE}):
            with self.assertRaises(ValueError):
                entries.check_judge(bad)


if __name__ == "__main__":
    unittest.main()
