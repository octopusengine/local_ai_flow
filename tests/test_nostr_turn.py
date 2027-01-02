import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import james
from lib import nostr_mcp as mcp
from lib.nostr_turn import execution_mode, prepare_execution
from lib.super_tools import add_super_tools


class LastRequestTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.scope = james.ProjectToolScope(self.root)
        self.db = self.root / "messages.db"
        args = SimpleNamespace(db=self.db, friends="friends", user_profile=SimpleNamespace(pub_key="own"),
                               key_env="test", env=None, timeout=1)
        policy = dict(enabled=True, max_list_messages=5, max_reply_length=1000)
        self.friends = {"holinky": "friend"}
        self.sync = self.mock(mcp, "nostr_sync", {"ok": True, "messages_added": 0})
        self.mock(mcp, "_policy", policy)
        self.mock(mcp, "_args", args)
        self.mock(mcp.cli_nostr, "load_friends", self.friends)
        self.mock(mcp.cli_nostr, "friend_public_key", None).side_effect = lambda value: SimpleNamespace(hex=lambda: value)
        self.mock(mcp.cli_nostr, "message_relay_limit", 1)
        self.mock(mcp.cli_nostr, "select_live_relays", ["relay"])
        self.mock(mcp.cli_nostr, "get_env_value", "fake")
        self.mock(mcp.cli_nostr, "normalize_private_key", "fake")
        self.send = self.mock(mcp.nostr_runner, "send_nip17_message", SimpleNamespace(
            recipient_event_id="new-out", confirmed_relays=["relay"], delivery_status="confirmed 1/1",
            rumor_id="rumor", rumor_created_at=500, sender_pubkey="own", recipient_pubkey="friend"))

    def mock(self, module, name, value):
        p = patch.object(module, name, return_value=value)
        self.addCleanup(p.stop)
        return p.start()

    def save(self, event, stamp, sender="friend", recipient="own", content="Pošli mi kurz BTC"):
        return mcp.message_db.record_message(
            self.db, direction="sent" if sender == "own" else "received", relay="relay", event_id=event,
            rumor_id=event, rumor_created_at=stamp, sender_pubkey=sender, recipient_pubkey=recipient,
            content=content, delivery_status="ok")

    def test_commands(self):
        self.assertEqual(execution_mode("/nostr"), "pending")
        self.assertEqual(execution_mode("  /NOSTR  "), "pending")
        self.assertIsNone(execution_mode("/nostr unknown"))
        for text in ("proveď poslední", "nacti a proved posledni", "načti nostr a vykonej poslední", "/nostr last"):
            self.assertEqual(execution_mode(text), "last")
        self.assertEqual(execution_mode("načti nostr zprávy a vykonej"), "pending_first")
        for text in ("vypiš poslední", "neprováděj poslední", "spusť poslední příkaz",
                     "načti jen nové nostr zprávy a vykonej", "uprav kód pro proveď poslední"):
            self.assertIsNone(execution_mode(text))

    @patch("builtins.input", side_effect=AssertionError("Unexpected console prompt"))
    def test_pending_batch_then_empty(self, _input):
        ids = [self.save("one", 1), self.save("two", 2)]
        self.save("unknown", 3, "other")
        session = james.CoworkSession(self.root, agent_id="super", tool_schema_profile="super",
                                      db_enabled=False, log_enabled=False, max_steps=6)
        history = [{"role": "system", "content": james.cowork_system_prompt(session)}]
        actions = []
        for uid in ids:
            actions.extend([("nostr_mark_handled", dict(message_id=uid, report="ok")),
                            ("nostr_reply", dict(message_id=uid, text=f"result {uid}"))])

        def model(messages):
            last = messages[-1]
            if last["role"] == "user":
                batch = json.loads(last["content"].split("\n")[-1])
                self.assertEqual([r["id"] for r in batch], ids)
            else:
                self.assertTrue(json.loads(last["content"])["ok"])
            if not actions:
                return {"message": {"role": "assistant", "content": "OK"}}
            tool, args = actions.pop(0)
            return {"message": {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": tool, "arguments": args}}]}}

        result = vars(self.send.return_value)
        self.send.side_effect = [SimpleNamespace(**{**result, "recipient_event_id": f"sent-{uid}"}) for uid in ids]
        with patch.object(james.AgentEngine, "_call_ollama", side_effect=model) as call, patch("builtins.print"):
            config = james.load_james_config()
            james.run_cowork_prompt(config, session, history, "/nostr")
            self.assertEqual(call.call_count, 5)
            empty = james.run_cowork_prompt(config, session, history, "/nostr")
            self.assertEqual(empty.status, "completed")
            self.assertEqual(call.call_count, 5)
        self.assertEqual(self.sync.call_count, 2)
        self.assertEqual(self.send.call_count, 2)
        for uid in ids:
            self.assertEqual(mcp.message_db.get_message(self.db, uid)["reply_content"], f"result {uid}")

    def test_repeated_last_and_reply(self):
        first = self.save("first", 1)
        self.save("second", 2)
        last = self.save("third", 2)
        mcp.message_db.mark_message_handled(self.db, last, "old")
        mcp.message_db.record_message_reply(self.db, last, event_id="original", status="ok", content="old")
        self.save("old-out", 3, "own", "friend")
        self.save("untrusted", 4, "other")
        self.save("wrong-profile", 5, "friend", "other")
        for i in range(25):
            self.save(f"older-{i}", 0, "other")
        self.assertEqual(self.save("third", 2), last)
        self.assertFalse(mcp.nostr_list_messages()["messages"])
        with self.assertRaises(mcp.NostrMcpError):
            mcp.nostr_reply(last, "not allowed")
        for mode in ("pending_first", "last"):
            tools = james.build_file_tools(self.scope)
            rows = prepare_execution(tools, mode, james.ToolPolicy.CODE)
            self.assertEqual([r["id"] for r in rows], [last])
            add_super_tools(tools, self.scope, james.ToolPolicy.CODE)
            mark = tools["nostr_mark_handled"].function
            with self.assertRaises(ValueError):
                mark(message_id=first, report="invalid")
            mark(message_id=last, report="new")
            with patch("builtins.input", side_effect=AssertionError("Unexpected approval")):
                reply = tools["nostr_reply"].function
                reply(message_id=last, text="new")
                self.assertIn("already attempted", reply(message_id=last, text="duplicate"))
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(self.sync.call_count, 2)
        row = mcp.message_db.get_message(self.db, last)
        self.assertEqual(row["handling_report"], "new")
        self.assertEqual(row["reply_event_id"], "original")

    @patch("builtins.input", side_effect=AssertionError("Unexpected approval"))
    def test_autonomous_friend_send(self, _input):
        tools = james.build_file_tools(self.scope)
        add_super_tools(tools, self.scope, james.ToolPolicy.CODE)
        send = tools["nostr_send_friend"].function
        self.assertTrue(json.loads(send(friend_name="holinky", text="test"))["ok"])
        self.assertEqual(self.send.call_args.args[1:3], ("friend", "test"))
        self.friends.clear()
        with self.assertRaises(mcp.NostrMcpError):
            send(friend_name="holinky", text="test")
        self.send.assert_called_once()

    @patch("builtins.input", side_effect=AssertionError("Unexpected approval"))
    def test_revocation_after_mark_and_observe(self, _input):
        uid = self.save("test", 1)
        tools = james.build_file_tools(self.scope)
        prepare_execution(tools, "last", james.ToolPolicy.CODE)
        add_super_tools(tools, self.scope, james.ToolPolicy.CODE)
        tools["nostr_mark_handled"].function(message_id=uid, report="ok")
        self.friends.clear()
        with self.assertRaises(mcp.NostrMcpError):
            tools["nostr_reply"].function(message_id=uid, text="test")
        tools = james.build_file_tools(self.scope, james.ToolPolicy.OBSERVE)
        add_super_tools(tools, self.scope, james.ToolPolicy.OBSERVE)
        self.assertIn("observe", tools["nostr_reply"].function(message_id=uid, text="test"))
        self.assertIn("observe", tools["nostr_send_friend"].function(friend_name="holinky", text="test"))
        self.send.assert_not_called()

    def test_pending_and_revocation(self):
        uid = self.save("test", 1)
        tools = james.build_file_tools(self.scope)
        rows = prepare_execution(tools, "pending_first", james.ToolPolicy.CODE)
        self.assertNotIn("execution_requested", rows[0])
        prepare_execution(tools, "last", james.ToolPolicy.CODE)
        self.friends.clear()
        with self.assertRaises(mcp.NostrMcpError):
            tools["nostr_mark_handled"].function(message_id=uid, report="refused")
        self.assertIsNone(mcp.latest_request())

    @patch("builtins.input", side_effect=AssertionError("Unexpected console prompt"))
    @patch("lib.hw_mcp.device_runner.run_device_tool")
    def test_remote_led_turn(self, ble, _input):
        uid = self.save("led", 1, content="Rozsviť LED")
        ble.return_value = SimpleNamespace(ok=True, device_id="test-led", tool_id="led-on",
            description="LED on", connected=True, authentication_sent=True, sent=(),
            notifications=(), duration_ms=10, diagnostics=(), error=None)
        session = james.CoworkSession(self.root, agent_id="super", tool_schema_profile="super",
                                      db_enabled=False, log_enabled=False, max_steps=5)
        history = [{"role": "system", "content": james.cowork_system_prompt(session)}]
        def model(messages):
            last = messages[-1]
            if last["role"] == "user":
                self.assertIn("Rozsviť LED", last["content"])
                tool, args = "hardware_run_action", dict(device_id="test-led", action_id="led-on")
            else:
                self.assertTrue(json.loads(last["content"])["ok"])
                if last["tool_name"] == "hardware_run_action":
                    tool, args = "nostr_mark_handled", dict(message_id=uid, report="LED on sent")
                elif last["tool_name"] == "nostr_mark_handled":
                    tool, args = "nostr_reply", dict(message_id=uid, text="LED on sent")
                else:
                    return {"message": {"role": "assistant", "content": "OK"}}
            return {"message": {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": tool, "arguments": args}}]}}
        with patch.object(james.AgentEngine, "_call_ollama", side_effect=model), patch("builtins.print"):
            james.run_cowork_prompt(james.load_james_config(), session, history, "načti nostr a poslední zprávu vykonej")
        ble.assert_awaited_once()
        self.assertEqual(ble.call_args.args[2:4], ("test-led", "led-on"))
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[1:3], ("friend", "LED on sent"))
        self.assertTrue(mcp.message_db.get_message(self.db, uid)["replied_at"])

    def test_interactive_turn(self):
        uid = self.save("test", 1)
        self.save("out", 2, "own", "friend")
        session = james.CoworkSession(self.root, agent_id="super", tool_schema_profile="super",
                                      db_enabled=False, log_enabled=False, max_steps=4)
        history = [{"role": "system", "content": james.cowork_system_prompt(session)}]
        def model(messages):
            if messages[-1]["role"] == "tool":
                self.assertEqual(json.loads(messages[-1]["content"])["BTC"]["CZK"], 123)
                return {"message": {"role": "assistant", "content": "OK"}}
            selected = json.loads(messages[-1]["content"].split("\n")[-1])
            self.assertEqual(selected[0]["id"], uid)
            self.assertTrue(selected[0]["execution_requested"])
            return {"message": {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "bitcoin_price", "arguments": {}}}]}}
        ticker = dict(id="btc-bitcoin", last_updated="date",
                      quotes={c: {"price": 123} for c in ("USD", "EUR", "CZK")})
        with patch.object(james.AgentEngine, "_call_ollama", side_effect=model), \
                patch("lib.extended_plus.download", return_value=json.dumps(ticker)) as get, \
                patch("builtins.print"):
            for prompt in ("načti nostr zprávy a vykonej", "proveď poslední", "/nostr last"):
                james.run_cowork_prompt(james.load_james_config(), session, history, prompt)
        self.assertEqual(self.sync.call_count, 3)
        self.assertEqual(get.call_count, 3)
