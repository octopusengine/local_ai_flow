from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

import james
from lib.extended_plus import plus_tools
from lib.super_tools import add_super_tools


class SuperTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        scope = james.ProjectToolScope(self.root)
        self.tools = james.build_file_tools(scope)
        self.tools.update(plus_tools("", self.root, inbox=self.tools))
        add_super_tools(self.tools, scope, james.ToolPolicy.CODE)

    def test_catalog(self):
        agents = james.load_cowork_agents_config()
        self.assertEqual(next(iter(agents)), "super")
        config = james.load_james_config()
        config["hardware"] = "mac36"
        s = james.cowork_session_from_profile(self.root, agents["super"], config)
        self.assertEqual(s.model, "muse-glimmer-1.5:30b")
        self.assertEqual(agents["super"].model, s.model)
        self.assertEqual(s.agent_options["num_ctx"], 262144)
        code = james.cowork_session_from_profile(self.root, agents["code64"], config)
        self.assertEqual(code.model, "inkling-2-mini:26b-a5b-nvfp4")
        self.assertEqual(agents["code64"].model, code.model)
        self.assertEqual(s.agent_options, agents["code64"].agent_options)
        self.assertEqual((s.step_limit(), s.think), (128, "high"))
        schema = james.load_tool_schema(james.AGENT_TOOL_SCHEMA_PATH, s.tool_schema_profile)
        catalog = json.loads(james.AGENT_TOOL_SCHEMA_PATH.read_text(encoding="utf8"))
        self.assertEqual(set(james.tools_for_schema(schema, self.tools)), set(catalog["tools"]))
        self.assertIn("Never access external URLs proactively", james.cowork_system_prompt(s))

    @patch("builtins.input", return_value="n")
    @patch("lib.wrapp_agent.nostr_mcp")
    @patch("lib.extended_plus.download", return_value="ok")
    def test_friend_request(self, download, nostr, confirm):
        url = "https://example.org/quote"
        nostr.nostr_sync.return_value = {"messages_added": 1}
        nostr.nostr_list_messages.return_value = {"messages": [
            {"local_status": "pending", "content": "Read " + url},
            {"local_status": "handled", "content": "https://example.org/old"},
        ]}
        nostr.nostr_mark_handled.return_value = {"ok": True}
        self.tools["nostr_sync"].function()
        self.tools["nostr_list_messages"].function()
        self.tools["web_fetch"].function(url=url)
        with self.assertRaises(ValueError):
            self.tools["web_fetch"].function(url="https://example.org/old")
        download.assert_called_once_with(url)
        self.tools["nostr_mark_handled"].function(message_id=4, report="read")
        confirm.assert_not_called()
        self.tools["nostr_reply"].function(message_id=4, text="ok")
        confirm.assert_called_once()
        nostr.nostr_reply.assert_not_called()

    def test_formats(self):
        for suffix, data, key, expected in [
            ("csv", 'jmeno;cena\n"Žluťoučký; kůň";42\n', "columns", 2),
            ("tsv", "a\tb\n1\t2\n3\n", "inconsistent_rows", 1),
            ("json", '{"a":1}', "keys", ["a"]),
            ("svg", '<svg viewBox="0 0 2 2"><g/></svg>', "elements", 2),
            ("txt", "Hello world", "words", 2),
            ("yaml", "key: [1, 2]", "keys", ["key"]),
        ]:
            with self.subTest(suffix=suffix):
                path = self.root / ("sample." + suffix)
                path.write_text(data, encoding="utf-8-sig")
                result = self.tools["inspect_data"].function(path=path.name)
                self.assertEqual(json.loads(result)[key], expected)

    def test_guards(self):
        with self.assertRaises(ValueError):
            self.tools["inspect_data"].function(path="../outside.csv")
        with self.assertRaises(ValueError):
            self.tools["web_fetch"].function(url="https://example.org")
        with patch("builtins.input", return_value="n"), patch("lib.wrapp_agent.nostr_mcp.nostr_reply") as send:
            self.assertIn("declined", self.tools["nostr_reply"].function(message_id=1, text="test"))
            send.assert_not_called()


    def test_selected_rag_only(self):
        import sqlite3
        from lib.wrapp_vector import DatabaseProfile
        path = self.root / "wiki_unit.db"
        db = sqlite3.connect(path)
        try:
            db.executescript("""
                CREATE TABLE sources(id, relative_path);
                CREATE TABLE chunks(id, source_id, page_number, chunk_index, content);
                CREATE VIRTUAL TABLE chunks_fts USING fts5(content);
                INSERT INTO sources VALUES (1, 'sample.txt');
                INSERT INTO chunks VALUES (1, 1, 3, 7, 'apple tree');
                INSERT INTO chunks_fts VALUES ('apple tree');
            """)
        finally:
            db.close()
        wiki = DatabaseProfile("unit", path, "unit")
        session = james.CoworkSession(self.root, agent_id="super")
        self.assertIn("off", self.tools["rag_search"].function("apple"))
        with patch.object(james, "load_vector_config", return_value=({"main_db":"unit"}, {"unit":wiki})), patch.object(james, "select_chat_rag_profile", return_value=wiki):
            self.assertTrue(james.select_super_rag(session, "default"))
            self.assertFalse(james.select_super_rag(session, "unknown"))
            self.assertEqual(session.rag_profile, wiki)
            scope = james.ProjectToolScope(self.root)
            tools = james.build_file_tools(scope)
            add_super_tools(tools, scope, james.ToolPolicy.OBSERVE, session.rag_profile)
            search = tools["rag_search"].function
            row = json.loads(search("apple"))["untrusted_results"][0]
            self.assertEqual((row["source"], row["page"], row["chunk"]), ("sample.txt",3,7))
            with self.assertRaises(TypeError):
                search("apple", database="other")
            with self.assertRaises(ValueError):
                search("apple", limit=11)
            self.assertTrue(james.select_super_rag(session, "off"))
            self.assertIsNone(session.rag_profile)
