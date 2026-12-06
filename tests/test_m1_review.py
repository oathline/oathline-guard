"""FABLE 00:43 Fri 4 Dec 2026, review of the M-1 fix (ea3d926): R-2 to R-4, red first.

  R-2 an upstream notification about resources or prompts reaches the client only when the operator listed that kind; a
      notifications/resources/updated only for a listed URI (it names one). Everything else is dropped.
  R-3 a listed resources/read sends the upstream {"uri": ...} only, never the rest of the client's params.
  R-4 a read list with a member that is not a string keeps the strings and says on stderr that an entry was ignored; and, once a kind
      is offered, an unlisted item gets the protocol's code: -32002 (resource not found) for resources/read, -32602 for prompts/get.
"""
import json
import os
import time
import unittest

from tests.test_m1_resources_prompts import M1Case

NOTE_METHODS = ("notifications/resources/list_changed", "notifications/resources/updated", "notifications/prompts/list_changed")


class R2_Notifications(M1Case):
    def notes_after_a_call(self, g):
        self.assertFalse(g.tool("read_a")["result"]["isError"])
        deadline = time.monotonic() + 10
        while not any((n.get("params") or {}).get("data") == "notes-done" for n in g.notifications):
            self.assertLess(time.monotonic(), deadline, "the sentinel log message never arrived")
            g.wait_notification("notifications/message", timeout=1.0)
        return [(n["method"], (n.get("params") or {}).get("uri")) for n in g.notifications if n["method"] in NOTE_METHODS]

    def test_r2_nothing_listed_nothing_passes(self):
        g = self.guard({"server": "up", "reads": ["read_a"]})
        g.start()
        self.assertEqual(self.notes_after_a_call(g), [])

    def test_r2_listed_kind_and_uri_only(self):
        g = self.guard({"server": "up", "reads": ["read_a"], "resources": ["mem://ok"]})
        g.start()
        self.assertEqual(self.notes_after_a_call(g), [("notifications/resources/list_changed", None),
                                                      ("notifications/resources/updated", "mem://ok")])

    def test_r2_prompts_listed(self):
        g = self.guard({"server": "up", "reads": ["read_a"], "prompts": ["ok_prompt"]})
        g.start()
        self.assertEqual(self.notes_after_a_call(g), [("notifications/prompts/list_changed", None)])


class R3_ReadForwardsTheUriOnly(M1Case):
    def test_r3(self):
        g = self.guard({"server": "up", "reads": [], "resources": ["mem://ok"]})
        g.start()
        r = g.call("resources/read", {"uri": "mem://ok", "_meta": {"progressToken": 7}, "extra": "x"})
        self.assertEqual(r["result"]["contents"][0]["text"], "contents of mem://ok")
        with open(os.path.join(self.root, "upstream.log"), encoding="utf-8") as fh:
            rows = [json.loads(ln) for ln in fh if ln.strip()]
        self.assertEqual([r["params"] for r in rows if r.get("method") == "resources/read"], [{"uri": "mem://ok"}])


class R4_MixedListAndCodes(M1Case):
    def test_r4_a_non_string_member_is_ignored_and_said(self):
        g = self.guard({"server": "up", "reads": [], "resources": ["mem://ok", 5], "prompts": [None, "ok_prompt"]})
        self.assertEqual(set(g.start()["result"]["capabilities"]), {"tools", "resources", "prompts"})
        self.assertIn("result", g.call("resources/read", {"uri": "mem://ok"}))
        self.assertIn("result", g.call("prompts/get", {"name": "ok_prompt"}))
        err = "".join(g.stderr_lines)
        self.assertIn("'resources': 1 entry that is not a string ignored", err)
        self.assertIn("'prompts': 1 entry that is not a string ignored", err)

    def test_r4_codes(self):
        g = self.guard({"server": "up", "reads": [], "resources": ["mem://ok"], "prompts": ["ok_prompt"]})
        g.start()
        self.assertRefused(g.call("resources/read", {"uri": "mem://secret"}), "unlisted resource", -32002)
        self.assertRefused(g.call("prompts/get", {"name": "other_prompt"}), "unlisted prompt", -32602)

    def test_r4_kind_not_offered_stays_method_not_found(self):
        g = self.guard({"server": "up", "reads": [], "resources": ["mem://ok"]})
        g.start()
        self.assertRefused(g.call("prompts/get", {"name": "ok_prompt"}), "prompts not listed", -32601)
        self.assertRefused(g.call("prompts/list"), "prompts not listed", -32601)


if __name__ == "__main__":
    unittest.main()
