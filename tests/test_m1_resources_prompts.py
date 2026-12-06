"""M-1 (Oathline Phase 0 audit, Thu 3 Dec 2026; Claude 12:50 Thu item 2), red first.

The README says "Reads on your list pass untouched; everything else is held". v0.2.0 passed resources/list, resources/read,
resources/templates/list, prompts/list and prompts/get to the real server whenever it offered them, whatever the read list said.
From here they pass ONLY when the operator's read list names them (fail closed):
  - reads.json may carry "resources": [exact URIs] and "prompts": [exact names], beside "reads" (tools);
  - resources/read passes only for a listed URI; prompts/get only for a listed name;
  - resources/list and resources/templates/list pass only when at least one resource is listed; prompts/list only when at least one
    prompt is listed (the operator has said yes to that kind);
  - initialize offers resources / prompts only when the upstream offers them AND the operator listed at least one;
  - anything else is answered -32601 and NEVER reaches the upstream; a list that is not a list of strings counts as empty.
They are refused, not proposals: a resource read through a person's yes is a later choice, not this fix.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

from tests.client import Client

ALL = (("resources/list", None), ("resources/templates/list", None), ("resources/read", {"uri": "mem://ok"}),
       ("resources/read", {"uri": "mem://secret"}), ("prompts/list", None), ("prompts/get", {"name": "ok_prompt"}),
       ("prompts/get", {"name": "other_prompt"}))


class M1Case(unittest.TestCase):
    MODE = "rich"

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="oathline-guard-m1-")
        self.addCleanup(shutil.rmtree, self.root, True)

    def guard(self, lists, server="up"):
        path = os.path.join(self.root, "reads.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(lists, fh)
        argv = [sys.executable, "-m", "oathline_guard", "run", "--server", server, "--reads", path, "--home",
                os.path.join(self.root, "home"), "--", sys.executable, "-m", "tests.fake_upstreams", self.MODE]
        g = Client(argv, extra_env={"FAKE_LOG": os.path.join(self.root, "upstream.log")})
        self.addCleanup(g.close)
        return g

    def reached(self):
        """Every resources/* or prompts/* request that reached the upstream: (method, uri or name)."""
        p = os.path.join(self.root, "upstream.log")
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as fh:
            rows = [json.loads(ln) for ln in fh if ln.strip()]
        return [(r["method"], (r.get("params") or {}).get("uri") or (r.get("params") or {}).get("name")) for r in rows if "method" in r]

    def assertRefused(self, r, what, code=-32601):
        self.assertIn("error", r, f"{what} was passed: {r}")
        self.assertEqual(r["error"]["code"], code, what)


class M1a_NothingListed(M1Case):
    def test_m1a_no_resource_or_prompt_reaches_the_upstream(self):
        g = self.guard({"server": "up", "reads": ["read_a"]})
        caps = g.start()["result"]["capabilities"]
        self.assertEqual(set(caps), {"tools"}, "resources/prompts offered although the operator listed none")
        for method, params in ALL:
            self.assertRefused(g.call(method, params), f"{method} {params}")
        self.assertEqual(self.reached(), [], "a request reached the real server")
        self.assertFalse(g.tool("read_a")["result"]["isError"])                      # tool reads still pass

    def test_m1a_no_read_list_at_all(self):
        argv = [sys.executable, "-m", "oathline_guard", "run", "--server", "up", "--home", os.path.join(self.root, "home"),
                "--", sys.executable, "-m", "tests.fake_upstreams", "rich"]
        g = Client(argv, extra_env={"FAKE_LOG": os.path.join(self.root, "upstream.log")})
        self.addCleanup(g.close)
        self.assertEqual(set(g.start()["result"]["capabilities"]), {"tools"})
        for method, params in ALL:
            self.assertRefused(g.call(method, params), f"{method} {params}")
        self.assertEqual(self.reached(), [])


class M1b_ListedPassUnlistedRefused(M1Case):
    LISTS = {"server": "up", "reads": ["read_a"], "resources": ["mem://ok"], "prompts": ["ok_prompt"]}

    def test_m1b_capabilities_mirror_upstream_and_list(self):
        caps = self.guard(self.LISTS).start()["result"]["capabilities"]
        self.assertEqual(set(caps), {"tools", "resources", "prompts"})

    def test_m1b_listed_pass_with_the_upstreams_answer(self):
        g = self.guard(self.LISTS)
        g.start()
        r = g.call("resources/read", {"uri": "mem://ok"})
        self.assertEqual(r["result"]["contents"][0]["text"], "contents of mem://ok")
        r = g.call("prompts/get", {"name": "ok_prompt"})
        self.assertEqual(r["result"]["messages"][0]["content"]["text"], "prompt ok_prompt")
        for method in ("resources/list", "resources/templates/list", "prompts/list"):
            self.assertIn("result", g.call(method), method)
        self.assertEqual(self.reached(), [("resources/read", "mem://ok"), ("prompts/get", "ok_prompt"), ("resources/list", None),
                                          ("resources/templates/list", None), ("prompts/list", None)])

    def test_m1b_unlisted_never_reach_the_upstream(self):
        g = self.guard(self.LISTS)
        g.start()
        for method, params, code in (("resources/read", {"uri": "mem://secret"}, -32002), ("resources/read", {"uri": "MEM://OK"}, -32002),
                                     ("resources/read", {"uri": "mem://ok/"}, -32002), ("resources/read", {}, -32002),
                                     ("resources/read", {"uri": ["mem://ok"]}, -32002), ("prompts/get", {"name": "other_prompt"}, -32602),
                                     ("prompts/get", {"name": "OK_PROMPT"}, -32602), ("prompts/get", {}, -32602)):
            self.assertRefused(g.call(method, params), f"{method} {params}", code)   # R-4: the protocol's codes once the kind is offered
        self.assertEqual(self.reached(), [])

    def test_m1b_refusal_says_nothing_was_sent(self):
        g = self.guard(self.LISTS)
        g.start()
        msg = g.call("resources/read", {"uri": "mem://secret"})["error"]["message"]
        self.assertIn("not on the operator's list", msg)
        self.assertIn("Nothing was sent to the server", msg)


class M1c_OneKindOnly(M1Case):
    def test_m1c_resources_listed_prompts_not(self):
        g = self.guard({"server": "up", "reads": [], "resources": ["mem://ok"]})
        self.assertEqual(set(g.start()["result"]["capabilities"]), {"tools", "resources"})
        self.assertIn("result", g.call("resources/list"))
        for method, params in (("prompts/list", None), ("prompts/get", {"name": "ok_prompt"})):
            self.assertRefused(g.call(method, params), method)
        self.assertEqual(self.reached(), [("resources/list", None)])


class M1d_BadListsFailClosed(M1Case):
    def test_m1d_not_a_list(self):
        g = self.guard({"server": "up", "reads": ["read_a"], "resources": "mem://ok", "prompts": {"ok_prompt": True}})
        self.assertEqual(set(g.start()["result"]["capabilities"]), {"tools"})
        for method, params in ALL:
            self.assertRefused(g.call(method, params), f"{method} {params}")
        self.assertEqual(self.reached(), [])

    def test_m1d_list_for_another_server(self):
        g = self.guard({"server": "other", "reads": ["read_a"], "resources": ["mem://ok"], "prompts": ["ok_prompt"]})
        self.assertEqual(set(g.start()["result"]["capabilities"]), {"tools"})
        for method, params in ALL:
            self.assertRefused(g.call(method, params), f"{method} {params}")
        self.assertEqual(self.reached(), [])


class M1e_UpstreamOffersNone(M1Case):
    MODE = "pages"                                             # tools only: no resources, no prompts

    def test_m1e_listed_but_not_offered(self):
        g = self.guard({"server": "up", "reads": [], "resources": ["mem://ok"], "prompts": ["ok_prompt"]})
        self.assertEqual(set(g.start()["result"]["capabilities"]), {"tools"})
        for method, params in ALL:
            self.assertRefused(g.call(method, params), f"{method} {params}")


if __name__ == "__main__":
    unittest.main()
