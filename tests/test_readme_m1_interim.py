"""M-1 (Oathline Phase 0 audit, Thu 3 Dec 2026), the release words for 0.3.0 (Claude, Sun 6 Dec 2026; FABLE 13:53 / 13:55).

0.2.0's README said the interim line "Resource and prompt reads are not held: they pass to the server." (a47dfdd). The M-1 fix
(91869dc) passes a resources/read or prompts/get only when reads.json names that exact URI or prompt name; any other is REFUSED,
not held, and never reaches the server. Once one of a kind is listed, the listings (resources/list, resources/templates/list,
prompts/list) pass whole: every name, URI and description the server has. The README, CHANGELOG and release notes say exactly that,
and 0.3.0 is a breaking change for a 0.2.0 user whose resources and prompts passed unlisted.
"""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

M1_LINE = ("- Tool calls on your list pass through; every other tool call is held and is not sent to the server until the yes. "
           "A resource or prompt read passes only when your list names that exact URI or prompt name; any other is refused, not "
           "held, and never reaches the server.")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read().replace("\r\n", "\n")


def flat(text):
    return " ".join(text.split())


def section(text, start, end):
    i = text.index(start)
    j = text.index(end, i + len(start))
    return text[i:j]


class ReadmeM1Test(unittest.TestCase):
    def test_the_m1_sentence(self):
        self.assertIn(M1_LINE, read("README.md"))

    def test_the_interim_and_old_sentences_are_gone(self):
        for s in ("Resource and prompt reads are not held: they pass to the server.", "pass untouched", "everything else is held",
                  "the real server is not called until the yes"):
            self.assertNotIn(s, read("README.md"))

    def test_how_to_list_a_resource_or_a_prompt(self):
        part = flat(section(read("README.md"), "### Resources and prompts", "## What it guarantees"))
        self.assertIn('"resources"', part)                  # the reads.json keys, exactly as load_lists reads them
        self.assertIn('"prompts"', part)
        self.assertIn("exact URI", part)
        self.assertIn("exact prompt name", part)
        self.assertIn("refused", part)
        self.assertIn('{"server": "db", "reads": ["list_databases", "list_tables"], "resources": ["file:///reports/today.csv"], '
                      '"prompts": ["summarise"]}', part)

    def test_the_honest_limit_on_listings(self):
        part = flat(section(read("README.md"), "### Resources and prompts", "## What it guarantees"))
        self.assertIn("once one resource (or one prompt) is listed, the listings pass whole", part)
        self.assertIn("every name, URI and description the server has", part)


class ReleaseWordsTest(unittest.TestCase):
    def test_changelog_says_breaking_and_how_to_list(self):
        entry = flat(section(read("CHANGELOG.md"), "## 0.3.0", "## 0.2.0"))
        self.assertIn("Breaking", entry)
        self.assertIn('"resources"', entry)
        self.assertIn('"prompts"', entry)
        self.assertIn("refused", entry)
        self.assertIn("Nothing was sent to the server.", entry)
        self.assertIn("oathline>=0.3.0,<0.4", entry)        # the Core floor is unchanged (log, verify, block items need 0.3.0)

    def test_release_notes_say_breaking(self):
        notes = flat(read("RELEASE_NOTES_0.3.0.md"))
        self.assertIn("Breaking", notes)
        self.assertIn('"resources"', notes)
        self.assertIn('"prompts"', notes)
        self.assertNotIn("reads pass", notes)                # 0.2.0's words; 0.3.0 refuses unlisted reads


if __name__ == "__main__":
    unittest.main()
