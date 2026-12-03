"""M-1 (Oathline Phase 0 audit, Thu 3 Dec 2026; OATHLINE_CLAIM_FIXES v3 5632ec9fefa4; Saroj "yes all" Fri 4 Dec 10:02, INTERIM wording).

In 0.2.0 resources and prompts pass to the server whatever reads.json says (guard.py:29-30, 313-316), and even for tools the server is
called before the yes (initialize, tools/list). The README must say what 0.2.0 does until the M-1 code fix is released.
"""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def readme():
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
        return fh.read().replace("\r\n", "\n")


class ReadmeM1InterimTest(unittest.TestCase):
    def test_the_interim_sentence(self):
        self.assertIn("- Tool calls on your list pass through; every other tool call is held and is not sent to the server until the "
                      "yes. Resource and prompt reads are not held: they pass to the server.", readme())

    def test_the_old_sentence_is_gone(self):
        for s in ("pass untouched", "everything else is held", "the real server is not called until the yes"):
            self.assertNotIn(s, readme())


if __name__ == "__main__":
    unittest.main()
