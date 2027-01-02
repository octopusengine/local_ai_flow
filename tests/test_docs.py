import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import james
from lib import wrapp_docs as docs
from lib.super_tools import add_super_tools


class DocsTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.dir = self.root / "manual"
        self.dir.mkdir()
        self.config = self.root / "documentation.json"
        self.settings = {"enabled": True, "extensions": [".md", ".txt", ".json"],
                         "max_file_size": 1024, "sources": [
                             {"name": "local", "path": "manual", "recursive": True}]}
        self.save()
        replacement = patch.multiple(docs, ROOT=self.root, CONFIG=self.config)
        replacement.start()
        self.addCleanup(replacement.stop)
        (self.dir / "guide.md").write_text("# Návod\nPříkaz /rag\n```\n# example\n```\n## FAQ", encoding="utf8")
        (self.dir / "sub").mkdir()
        (self.dir / "sub/a.txt").write_text("ok")
        (self.dir / "index.json").write_text('{"options":["a","b"]}')

    def save(self):
        self.config.write_text(json.dumps(self.settings), encoding="utf8")

    def test_read_search_and_outline(self):
        self.assertEqual(docs.docs_search("PŘÍKAZ")["results"][0]["line"], 2)
        self.assertEqual(docs.docs_read("local", "guide.md", 2, 2)["text"], "Příkaz /rag")
        outline = docs.docs_outline("local", "guide.md")["outline"]
        self.assertEqual([x["line"] for x in outline], [1, 6])
        self.assertEqual(docs.docs_outline("local", "index.json")["outline"][0]["count"], 2)
        self.assertIn("sub/a.txt", docs.docs_list("local")["files"])
        self.settings["sources"][0]["recursive"] = False
        self.save()
        self.assertNotIn("sub/a.txt", docs.docs_list("local")["files"])
        self.settings["sources"][0]["files"] = ["index.json"]
        self.save()
        self.assertEqual(docs.docs_list("local")["files"], ["index.json"])
        self.assertEqual(docs.docs_search("/rag")["matches"], 0)
        self.settings["enabled"] = False
        self.save()
        with self.assertRaises(ValueError):
            docs.docs_sources()

    def test_boundary(self):
        for name in (".env.txt", "secret.json", "a.py", "password.md"):
            (self.dir / name).write_text("forbidden")
        (self.dir / "other.json").write_text('{"api_key":"forbidden"}')
        (self.dir / "large.txt").write_text("forbidden" * 300)
        (self.dir / "binary.txt").write_bytes(b"forbidden\x00")
        self.assertEqual(docs.docs_search("forbidden")["matches"], 0)
        for path in ("../documentation.json", str(self.config), "sub/../guide.md", "guide.md:stream",
                     "other.json", "large.txt", "binary.txt", ".env.txt", "a.py", "secret.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                docs.docs_read("local", path)
        with self.assertRaises(ValueError):
            docs.docs_read("local", "guide.md", 3, 1)
        self.settings["sources"][0]["path"] = "../"
        self.save()
        with self.assertRaises(ValueError):
            docs.docs_sources()

    def test_reparse_point_and_hardlink(self):
        from types import SimpleNamespace
        info = SimpleNamespace(st_mode=0, st_file_attributes=docs.stat.FILE_ATTRIBUTE_REPARSE_POINT)
        with patch.object(Path, "lstat", return_value=info):
            self.assertFalse(docs._safe(self.dir))
        original = Path.stat
        def linked(path, **kwargs):
            info = original(path, **kwargs)
            if path.name == "index.json":
                return SimpleNamespace(st_mode=info.st_mode, st_nlink=2, st_size=info.st_size)
            return info
        with patch.object(Path, "stat", linked):
            self.assertNotIn("index.json", docs.docs_list("local")["files"])


class DocsIntegrationTests(unittest.TestCase):
    def test_shortcuts_and_skill_without_rag(self):
        with TemporaryDirectory() as folder, patch("builtins.input", side_effect=AssertionError):
            scope = james.ProjectToolScope(Path(folder))
            tools = james.build_file_tools(scope)
            add_super_tools(tools, scope, james.ToolPolicy.OBSERVE)
            def run(command):
                return json.loads(tools["shortcut_run"].function(command=command))
            self.assertIn("nostr", {s["name"] for s in run("/docs")["sources"]})
            self.assertIn("nostr_mcp.md", run("/docs nostr")["files"])
            self.assertNotIn("james.json", run("/docs help")["files"])
            self.assertTrue(run("/help /rag")["matches"])
            self.assertEqual(run("/help bitcoin_price")["results"][0]["path"], "james_tools.md")
            self.assertEqual({r["source"] for r in run("/faq ollama")["results"]}, {"faq"})
            skill = json.loads(tools["skill_load"].function(name="james"))
            self.assertEqual(skill["unavailable_tools"], [])
            session = james.CoworkSession(scope.root, agent_id="super")
            self.assertEqual(james.super_console_command({}, session, [], "/help /rag"), "/help /rag")
            self.assertIn("docs_search", james.super_turn_input("$james Jak na RAG?", session, tools, "cz"))
            add_super_tools(tools, scope, james.ToolPolicy.CODE, allowed={"shortcut_run"})
            with self.assertRaises(ValueError):
                run("/help /rag")
