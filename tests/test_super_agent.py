from pathlib import Path
from tempfile import TemporaryDirectory
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import james
from lib import nostr_mcp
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
        self.assertEqual(len(schema), 61)
        self.assertIn("Never access external URLs proactively", james.cowork_system_prompt(s))

    @patch("builtins.input", side_effect=AssertionError("No approval for /db"))
    def test_db_read_single_task(self, _input):
        import sqlite3
        path = self.root / "archive.db"
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE tasks(uid INTEGER PRIMARY KEY, datetime, project, model, "
                       "prompt, answer, instruction, parameters)")
            for uid in (42, 43):
                db.execute("INSERT INTO tasks VALUES (?,?,?,?,?,?,?,?)",
                           (uid, "date", "project", "model", "/bye", f"odpověď {uid}", "private", "hidden"))
        db.close()
        original = path.read_bytes()
        scope = james.ProjectToolScope(self.root)
        add_super_tools(self.tools, scope, james.ToolPolicy.OBSERVE, database=path)
        read = self.tools["db_read"].function
        shortcut = self.tools["shortcut_run"].function
        expected = dict(id=42, datetime="date", project="project", model="model", prompt="/bye", answer="odpověď 42")
        self.assertEqual(json.loads(read(id=42)), expected)
        self.assertEqual(json.loads(shortcut(command="/db 42")), expected)
        for invalid in (True, 0, -1, 1.5, "42", [42, 43], 2**63, 999):
            with self.assertRaises(ValueError):
                read(id=invalid)
        for command in ("/db", "/db 42 43", "/db 42;SELECT", "/db -1", "/db 0"):
            with self.assertRaises(ValueError):
                shortcut(command=command)
        messages = []
        with patch.object(james, "PROJECT_ROOT", self.root), patch("builtins.print") as output:
            result = james.super_console_command({"main_db": path.name}, james.CoworkSession(self.root),
                                                 messages, "/db 42")
            self.assertEqual(result, "")
            self.assertEqual(json.loads(output.call_args.args[0]), expected)
        self.assertIn("odpověď 42", messages[-1]["content"])
        self.assertEqual(path.read_bytes(), original)
        add_super_tools(self.tools, scope, james.ToolPolicy.CODE, database=path, allowed={"shortcut_run"})
        with self.assertRaises(ValueError):
            self.tools["shortcut_run"].function(command="/db 42")

    def test_shortcut_presets_and_routes(self):
        run = self.tools["shortcut_run"].function
        self.assertIn("/table", self.tools["shortcut_list"].function(query="table"))
        self.assertEqual(json.loads(run(command="/summarize /table test"))["commands"], ["summarize", "table"])
        self.assertEqual(json.loads(run(command="/e2c /bye"))["input"], "/bye")
        self.assertEqual(json.loads(run(command="/cs /short text"))["commands"], ["shorten"])
        (self.root / "sample.txt").write_text("sample")
        self.assertIn("sample", run(command="/cat sample.txt"))
        for bad in ("/bye", "/tool --date-time", "/review /summarize text", "/cat ../outside", "/unknown"):
            with self.assertRaises(ValueError):
                run(command=bad)
        add_super_tools(self.tools, james.ProjectToolScope(self.root), james.ToolPolicy.CODE,
                        allowed={"shortcut_run", "skill_load"})
        with self.assertRaises(ValueError):
            self.tools["shortcut_run"].function(command="/cat sample.txt")
        self.assertIn("session_info", json.loads(self.tools["skill_load"].function(name="diagnostics"))["unavailable_tools"])

    def test_skill_resources_and_catalog(self):
        catalog = json.loads(self.tools["skill_list"].function())
        self.assertFalse(catalog["errors"])
        self.assertIn("nostr", [s["name"] for s in catalog["skills"]])
        load = self.tools["skill_load"].function
        self.assertFalse(json.loads(load(name="nostr"))["unavailable_tools"])
        read = self.tools["skill_read"].function
        self.assertIn("outside_window", read(name="nostr", path="references/status.md"))
        for path in ("../SKILL.md", "references/../../bitcoin/SKILL.md", "C:/file", "scripts/run.py"):
            with self.assertRaises(ValueError):
                read(name="nostr", path=path)
        with patch("lib.wrapp_skills.ROOT", self.root):
            folder = self.root / "sample"
            folder.mkdir()
            file = folder / "SKILL.md"
            file.write_text("invalid")
            self.assertIn("sample", json.loads(self.tools["skill_list"].function())["errors"])
            file.write_text("---\nname: sample\ndescription: Demo\n---\nnew body")
            self.assertEqual(json.loads(load(name="sample"))["instructions"], "new body")

    def test_skill_in_real_turn_with_mocked_model(self):
        session = james.CoworkSession(self.root, agent_id="super", tool_schema_profile="super",
                                      db_enabled=False, log_enabled=False, max_steps=4)
        messages = [{"role": "system", "content": james.cowork_system_prompt(session)}]
        prompt = "$nostr /short test"
        def model(history):
            if history[-1]["role"] == "user":
                self.assertIn("nostr_mark_handled", history[-1]["content"])
                self.assertIn("Zkra", history[-1]["content"])
                return {"message": {"role": "assistant", "content": "", "tool_calls": [
                    {"function": {"name": "skill_read", "arguments": {
                        "name": "nostr", "path": "references/status.md"}}}]}}
            self.assertIn("outside_window", history[-1]["content"])
            return {"message": {"role": "assistant", "content": "OK"}}
        with patch.object(james.AgentEngine, "_call_ollama", side_effect=model), patch("builtins.print"):
            james.run_cowork_prompt(james.load_james_config(), session, messages, prompt)
        self.assertEqual(messages[1]["content"], prompt)
        self.assertEqual(messages[-1]["content"], "OK")

    def test_super_skill_session(self):
        session = james.CoworkSession(self.root, agent_id="super")
        messages = [{"role": "system", "content": james.cowork_system_prompt(session)}]
        body = json.loads(self.tools["skill_load"].function(name="nostr"))["instructions"]
        self.assertNotIn(body, messages[0]["content"])
        def console(text):
            return james.super_console_command({}, session, messages, text)
        self.assertEqual(console("/skill nostr"), "")
        self.assertIn("nostr_mark_handled", james.super_turn_input("test", session, self.tools, "cz"))
        override = james.super_turn_input("$bitcoin /short test", session, self.tools, "cz")
        self.assertIn("bitcoin_price", override)
        self.assertEqual(session.active_skill, "nostr")
        with patch("builtins.print"):
            console("/skill reload")
        console("/skill off")
        self.assertEqual(james.super_turn_input("test", session, self.tools, "cz"), "test")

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
        nostr.nostr_reply.return_value = {"ok": True}
        self.tools["nostr_sync"].function()
        self.tools["nostr_list_messages"].function()
        self.tools["web_fetch"].function(url=url)
        with self.assertRaises(ValueError):
            self.tools["web_fetch"].function(url="https://example.org/old")
        download.assert_called_once_with(url)
        self.tools["nostr_mark_handled"].function(message_id=4, report="read")
        confirm.assert_not_called()
        self.tools["nostr_reply"].function(message_id=4, text="ok")
        confirm.assert_not_called()
        nostr.nostr_reply.assert_called_once_with(4, "ok")

    @patch("lib.nostr_mcp._policy", return_value={"enabled": True})
    @patch("lib.nostr_mcp._args")
    @patch("cli_nostr.load_friends", return_value={"holinky": "friend"})
    @patch("cli_nostr.friend_public_key")
    def test_archive_is_separate_from_queue(self, key, friends, args, policy):
        key.side_effect = lambda value: SimpleNamespace(hex=lambda: value, bech32=lambda: "npub1test")
        db = self.root / "messages.db"
        args.return_value = SimpleNamespace(db=db, friends="friends", user_profile=SimpleNamespace(
            identifier="test", pub_key="own"))
        for i, (sender, recipient) in enumerate([
            ("friend", "own"), ("own", "friend"), ("other", "own"), ("friend", "other")
        ], 1):
            nostr_mcp.message_db.record_message(
                db, direction="sent" if sender == "own" else "received", relay="relay",
                event_id=str(i), rumor_id=str(i), rumor_created_at=i, sender_pubkey=sender,
                recipient_pubkey=recipient, content=str(i), delivery_status="confirmed 1/1" if i == 2 else "ok")
        policy.return_value["max_list_messages"] = 5
        summary = json.loads(self.tools["nostr_queue_summary"].function())
        self.assertEqual((summary["superseded"], summary["outside_whitelist"], summary["visible"]), (1, 1, 0))
        search = self.tools["nostr_search_history"].function
        self.assertEqual(json.loads(search(friend_name="holinky", query="1"))["archive_only"][0]["message_id"], 1)
        for kwargs in ({"direction": "sent"}, {"until": "1999-01-01"}):
            self.assertFalse(json.loads(search(friend_name="holinky", query="1", **kwargs))["archive_only"])
        status = self.tools["nostr_delivery_status"].function
        self.assertEqual(json.loads(status(friend_name="holinky"))["confirmed_relays"], ["relay"])
        with self.assertRaises(nostr_mcp.NostrMcpError):
            status(friend_name="holinky", message_id=1)
        read = self.tools["nostr_conversation"].function
        with patch("builtins.input", side_effect=AssertionError):
            result = json.loads(read(friend_name="holinky"))
            self.assertEqual([m["content"] for m in result["archive_only"]], ["1", "2"])
            self.assertTrue(json.loads(read(friend_name="holinky", limit=1))["has_older"])
            self.assertEqual(json.loads(self.tools["nostr_public_key"].function()),
                             {"profile": "test", "npub": "npub1test", "hex": "own"})
        with self.assertRaises(nostr_mcp.NostrMcpError):
            read(friend_name="other")
        with self.assertRaises(nostr_mcp.NostrMcpError):
            read(friend_name="holinky", limit=21)
        policy.return_value = {"enabled": False}
        with self.assertRaises(nostr_mcp.NostrMcpError):
            read(friend_name="holinky")

    @patch("lib.nostr_mcp._local_checks", return_value={"ok": True, "checks": []})
    @patch("lib.nostr_mcp._args")
    @patch("cli_nostr.configured_relays", return_value=["a", "b"])
    @patch("cli_nostr.probe_relay")
    def test_diagnostics(self, probe, configured, args, local):
        args.return_value = SimpleNamespace(user_profile=SimpleNamespace(dm_relays=["b", "c"]), timeout=2)
        for down, expected in [(set(), "ok"), ({"c"}, "degraded"), ({"b", "c"}, "failed")]:
            probe.reset_mock()
            probe.side_effect = lambda url, *_: (url not in down, "test", 0.1)
            result = json.loads(self.tools["nostr_diagnostics"].function())
            self.assertEqual(result["status"], expected)
            self.assertEqual(probe.call_count, 3)
            self.assertEqual(result["groups"]["dm_inbox_relays"]["reachable"], 2 - len(down))

    @patch("lib.nostr_mcp._policy", return_value={"enabled": True})
    @patch("lib.nostr_mcp.nostr_inspect_inbox")
    def test_inbox_counts(self, inspect, policy):
        inspect.return_value = {"relays": [
            {"relay": "a", "event_ids": ["one", "one", "two"], "stored_count": 1, "error": ""},
            {"relay": "b", "error": "timeout"}]}
        result = json.loads(self.tools["nostr_inbox_check"].function())
        self.assertEqual(result["relays"], [
            {"relay": "a", "envelopes": 2, "stored": 1, "missing": 1},
            {"relay": "b", "error": "timeout"}])

    def test_compare_files(self):
        compare = self.tools["compare_files"].function
        for name, body in [("a", "first\nx"), ("b", "first\ny"), (".env", "secret")]:
            (self.root / name).write_text(body, encoding="utf-8")
        self.assertIn("+y", json.loads(compare(left="a", right="b"))["diff"])
        self.assertTrue(json.loads(compare(left="a", right="a"))["equal"])
        for name in (".env", "../escape"):
            with self.assertRaises(ValueError):
                compare(left=name, right="b")

    @patch("lib.super_tools.download")
    def test_exchange(self, download):
        download.return_value = ("01 Jan 2027 #1\nCountry|Currency|Amount|Code|Rate\n"
                                 "X|x|100|JPY|15.000\nY|y|1|EUR|25.000")
        convert = self.tools["exchange_rate"].function
        self.assertEqual(json.loads(convert(currency="jpy", amount=100))["converted"], 15)
        self.assertEqual(json.loads(convert(currency="JPY", target="eur", amount=100))["converted"], 0.6)
        with self.assertRaises(ValueError):
            convert(currency="BAD")

    @patch("lib.super_tools.requests.get")
    def test_running_models(self, get):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"models": [{"name": "local", "size": 20, "size_vram": 10}]}
        status = self.tools["ollama_status"].function
        self.assertEqual(json.loads(status())["models"][0]["vram_bytes"], 10)
        get.return_value.status_code = 503
        self.assertFalse(json.loads(status())["ok"])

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
        with patch("builtins.input", side_effect=AssertionError), patch("lib.hw_mcp.device_runner.run_device_tool") as run:
            result = self.tools["hardware_run_action"].function(device_id="test-led", action_id="led-toggle")
            self.assertFalse(json.loads(result)["ok"])
            run.assert_not_awaited()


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
