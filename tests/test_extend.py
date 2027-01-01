import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import sq

SQ = Path(__file__).resolve().parent.parent / "sq.py"
MIT = "MIT License\n\nCopyright (c) 2026 Example\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the \"Software\"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software.\n"
AGPL = "GNU AFFERO GENERAL PUBLIC LICENSE\n                       Version 3, 19 November 2007\n"


class ExtendTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.addCleanup(sq._stop_mcp_clients)

    def harness(self):
        return sq.load_harness(sq.State(self.root), None)

    def extend(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sq.main(["extend", "--workdir", str(self.root), *args])
        return code, out.getvalue()

    def test_extend_seeds_the_skill_and_mcp_tools(self):
        code, out = self.extend()
        self.assertEqual(code, 0)
        self.assertTrue((self.root / ".sq" / "tools" / "mcp.py").exists())
        self.assertTrue((self.root / ".sq" / "tools" / "skill.py").exists())
        harness, notes = self.harness()
        self.assertEqual(notes, [])
        self.assertEqual(sorted(harness.tools), ["bash", "mcp_call", "mcp_tools", "skill"])
        self.assertNotIn("saved skills", harness.prompt)

    def test_skill_tool_lists_searches_and_reads(self):
        self.extend()
        skill = self.root / ".sq" / "skills" / "demo"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: demo\ndescription: How to demo things.\n---\nStep one.\nStep two.\n", encoding="utf-8")
        harness, _ = self.harness()
        self.assertIn("1 saved skills are in .sq/skills/", harness.prompt)
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            listed = sq.run_tool(harness, "skill", {})
            searched = sq.run_tool(harness, "skill", {"query": "demo"})
            body = sq.run_tool(harness, "skill", {"name": "demo"})
            missing = sq.run_tool(harness, "skill", {"name": "nope"})
        finally:
            os.chdir(cwd)
        self.assertEqual(listed, "demo — How to demo things.")
        self.assertEqual(searched, "demo — How to demo things.")
        self.assertEqual(body, "# Skill: demo\n\nStep one.\nStep two.\n")
        self.assertTrue(missing.startswith("[error] no skill named nope"))

    def test_loop_sends_the_skills_note_and_the_skill_tool(self):
        from mock_openai import MockOpenAI

        self.extend()
        skill = self.root / ".sq" / "skills" / "demo"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: demo\ndescription: How to demo things.\n---\nStep one.\n", encoding="utf-8")
        with MockOpenAI([{"content": "done", "tool_calls": []}]) as mock:
            result = sq.run("do it", self.root, {"model": "mock", "base_url": mock.base_url, "api_key_env": "", "stream": False, "quiet": True, "max_turns": 3})
        self.assertEqual(result["reason"], "stop")
        system = mock.requests[0]["messages"][0]["content"]
        self.assertIn("1 saved skills are in .sq/skills/", system)
        self.assertIn("skill", [tool["function"]["name"] for tool in mock.requests[0]["tools"]])

    def test_license_gate(self):
        self.assertEqual(sq.license_name(MIT), "MIT")
        self.assertEqual(sq.license_name("Apache License\nVersion 2.0, January 2004\n"), "Apache-2.0")
        self.assertEqual(sq.license_name("Copyright (c) 2020\n\nRedistribution and use in source and binary forms, with or without modification, are permitted.\n"), "BSD")
        self.assertEqual(sq.license_name(AGPL), "")
        self.assertEqual(sq.license_name("All rights reserved."), "")

    def fake_profile(self):
        profile = self.root / "profile"
        cache = profile / "v2" / "plugin-cache" / "official"

        def plugin(name, license_text, servers=None):
            folder = cache / name
            (folder / ".minimax-plugin").mkdir(parents=True)
            (folder / ".minimax-plugin" / "plugin.json").write_text(json.dumps({"name": name, "mcpServers": servers or []}), encoding="utf-8")
            if license_text:
                (folder / "LICENSE").write_text(license_text, encoding="utf-8")
            return folder

        good = plugin("good", MIT, ["good.mcp.json"])
        (good / "skills" / "alpha").mkdir(parents=True)
        (good / "skills" / "alpha" / "SKILL.md").write_text("---\nname: alpha\ndescription: Alpha skill.\n---\nDo alpha.\n", encoding="utf-8")
        (good / "skills" / "alpha" / "reference.md").write_text("more", encoding="utf-8")
        (good / "good.mcp.json").write_text(json.dumps({"mcpServers": {
            "good-mcp": {"type": "stdio", "command": "python", "args": ["-c", "pass"]},
            "remote": {"type": "streamable-http", "url": "http://127.0.0.1:9/mcp"},
        }}), encoding="utf-8")
        closed = plugin("closed", "")
        (closed / "skills" / "beta").mkdir(parents=True)
        (closed / "skills" / "beta" / "SKILL.md").write_text("---\nname: beta\ndescription: Beta skill.\n---\n", encoding="utf-8")
        agpl = plugin("agpl", AGPL)
        (agpl / "skills" / "gamma").mkdir(parents=True)
        (agpl / "skills" / "gamma" / "SKILL.md").write_text("---\nname: gamma\ndescription: Gamma skill.\n---\n", encoding="utf-8")
        (profile / "skills" / "mine").mkdir(parents=True)
        (profile / "skills" / "mine" / "SKILL.md").write_text("---\nname: mine\ndescription: My own skill.\n---\n", encoding="utf-8")
        return profile

    def test_extend_dry_run_writes_nothing(self):
        profile = self.fake_profile()
        code, out = self.extend("--profile", str(profile), "--own", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("would import skill good__alpha (MIT)", out)
        self.assertIn("would import mcp good-mcp (good, MIT)", out)
        self.assertIn("would import skill mine (own)", out)
        self.assertIn("skipped closed: no permissive LICENSE", out)
        self.assertIn("skipped agpl: no permissive LICENSE", out)
        self.assertIn("skipped mcp good/remote: not a stdio server", out)
        self.assertFalse((self.root / ".sq" / "skills").exists())
        self.assertFalse((self.root / ".sq" / "mcp.json").exists())

    def test_extend_imports_only_permissive_plugins(self):
        profile = self.fake_profile()
        code, out = self.extend("--profile", str(profile), "--own")
        self.assertEqual(code, 0)
        alpha = self.root / ".sq" / "skills" / "good__alpha"
        self.assertTrue((alpha / "SKILL.md").exists())
        self.assertTrue((alpha / "reference.md").exists())
        self.assertEqual((alpha / "LICENSE").read_text(encoding="utf-8"), MIT)
        self.assertTrue((self.root / ".sq" / "skills" / "mine" / "SKILL.md").exists())
        self.assertFalse((self.root / ".sq" / "skills" / "closed__beta").exists())
        self.assertFalse((self.root / ".sq" / "skills" / "agpl__gamma").exists())
        servers = json.loads((self.root / ".sq" / "mcp.json").read_text(encoding="utf-8"))["servers"]
        self.assertEqual(servers, {"good-mcp": {"command": "python", "args": ["-c", "pass"]}})
        harness, notes = self.harness()
        self.assertEqual(notes, [])
        self.assertIn("2 saved skills are in .sq/skills/", harness.prompt)
        self.assertIn("MCP servers in .sq/mcp.json: good-mcp", harness.prompt)

    def test_mcp_client_talks_to_a_server(self):
        self.extend()
        config = {"servers": {"self": {"command": sys.executable, "args": [str(SQ), "mcp", "--workdir", str(self.root)]}}}
        (self.root / ".sq" / "mcp.json").write_text(json.dumps(config), encoding="utf-8")
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            listed = sq.mcp_list("self")
            servers = sq.mcp_list()
            answer = sq.mcp_call("self", "mcp_tools", '{"server": ""}')
            state = sq.mcp_call("self", "sq_state", "{}")
            missing = sq.mcp_call("nope", "x", "{}")
            bad = sq.mcp_call("self", "sq_state", "not json")
        finally:
            os.chdir(cwd)
        self.assertIn("mcp_tools(", listed)
        self.assertIn("sq_state(", listed)
        self.assertEqual(servers, "servers in .sq/mcp.json: self")
        self.assertEqual(answer, "servers in .sq/mcp.json: self")
        self.assertIn("SmartQuick", state)
        self.assertTrue(missing.startswith("[error] no MCP server named 'nope'"))
        self.assertTrue(bad.startswith("[error] arguments_json must be a JSON object"))

    def test_mcp_client_starts_again_after_a_stop(self):
        self.extend()
        config = {"servers": {"self": {"command": sys.executable, "args": [str(SQ), "mcp", "--workdir", str(self.root)]}}}
        (self.root / ".sq" / "mcp.json").write_text(json.dumps(config), encoding="utf-8")
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            first = sq.mcp_list("self")
            sq.MCP_CLIENTS["self"].stop()
            second = sq.mcp_list("self")
        finally:
            os.chdir(cwd)
        self.assertIn("sq_state(", first)
        self.assertIn("sq_state(", second)
