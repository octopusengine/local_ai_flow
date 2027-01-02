from contextlib import ExitStack, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import james
from lib import nostr_mcp as mcp
from lib.agent_console import AgentLine
from lib.nostr_live import LiveInbox


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        root = Path(self.stack.enter_context(TemporaryDirectory()))
        self.session = james.CoworkSession(root, agent_id="super", tool_schema_profile="super",
                                           db_enabled=False, log_enabled=False)
        self.args = SimpleNamespace(db=root / "dm.db", friends="contacts", verbose=False,
                                    user_profile=SimpleNamespace(pub_key="own"))
        self.friends = {"holinky": "friend"}
        self.patch(mcp, "_policy", return_value={"enabled": True, "max_receive_timeout": 30})
        self.patch(mcp, "_args", return_value=self.args)
        self.patch(mcp.cli_nostr, "checked_secret", return_value="fake")
        self.patch(mcp.cli_nostr, "inbox_urls", return_value=["wss://example.test"])
        self.patch(mcp.cli_nostr, "load_friends", return_value=self.friends)
        self.patch(mcp.cli_nostr, "friend_public_key",
                   side_effect=lambda key: SimpleNamespace(hex=lambda: key))

    def patch(self, obj, key, **kwargs):
        return self.stack.enter_context(patch.object(obj, key, **kwargs))

    def save(self, event, stamp, sender="friend", recipient="own", rumor=None):
        mcp.cli_nostr.record_local_message(
            self.args, direction="received", relay="relay", event_id=event,
            rumor_id=rumor or event, rumor_created_at=stamp, sender_pubkey=sender,
            recipient_pubkey=recipient, content="Jaký je kurz BTC?", delivery_status="received")

    def test_only_new_unique_verified_messages(self):
        self.save("before", 9999999999)
        live = LiveInbox(self.session)
        self.save("history", live.started - 1)
        self.save("foreign", live.started, sender="stranger")
        self.save("other", live.started, recipient="other")
        self.save("one", live.started)
        self.save("duplicate", live.started, rumor="one")
        self.save("two", live.started)
        self.assertEqual(live.next_request()[1][0][1], "one")
        mcp.message_db.record_message(self.args.db, direction="sent", relay="r", event_id="reply",
            rumor_id="out", rumor_created_at=live.started + 1, sender_pubkey="own",
            recipient_pubkey="friend", content="ok", delivery_status="ok")
        self.assertEqual(live.next_request()[1][0][1], "two")
        self.assertIsNone(live.next_request())
        self.save("three", live.started)
        self.friends.clear()
        self.assertIsNone(live.next_request())

    def test_receiver_signals_and_stops(self):
        live = LiveInbox(self.session)
        self.addCleanup(live.close)
        def receive(args):
            self.save("new", live.started)
            args.receive_cancel_event.wait(3)
            return 0
        receiver = self.patch(mcp.cli_nostr, "receive_friend_messages", side_effect=receive)
        live.thread.start()
        self.assertTrue(live.wake.wait(2))
        self.assertEqual(live.next_request()[1][0][1], "new")
        live.close()
        self.assertFalse(live.thread.is_alive())
        receiver.assert_called_once()

    def test_console_auto_dispatch_and_off(self):
        import time
        def receive(args):
            args.receive_status(1, 2)
            self.save("new", int(time.time()))
            args.receive_cancel_event.wait(3)
            return 0
        self.patch(mcp.cli_nostr, "receive_friend_messages", side_effect=receive)
        self.patch(james.sys.stdin, "isatty", return_value=True)
        self.patch(james.sys, "platform", new="win32")
        def idle():
            return ""
        self.stack.enter_context(patch("lib.agent_console.keyboard", return_value=nullcontext(idle)))
        self.stack.enter_context(patch("builtins.input", side_effect=["/nostr status", "/nostr on", "exit"]))
        output = self.stack.enter_context(patch("builtins.print"))
        self.patch(james.Terminal, "color", side_effect=lambda color, text: color + text)
        self.patch(james, "print_cowork_run")
        original_read = AgentLine.read
        commands = iter(["/nostr status", "/nostr off"])
        def read(editor, label, wake):
            if handled.called:
                self.assertEqual(label(), "gYou: ")
                return next(commands)
            self.assertTrue(wake.wait(2))
            return original_read(editor, label, wake)
        self.patch(AgentLine, "read", new=read)
        handled = self.patch(james, "run_cowork_prompt")
        with ExitStack() as cleanup:
            james._agent_console_loop({}, self.session, [{"role": "system", "content": "local"}], cleanup)
        handled.assert_called_once()
        self.assertEqual(handled.call_args.kwargs["live_selection"][0][1], "new")
        self.assertTrue(self.args.receive_cancel_event.is_set())
        output.assert_any_call("Nostr OFF")
        output.assert_any_call("Nostr ON — naslouchá | relé 1/2")

    def test_idle_status_redraw_preserves_line(self):
        live = LiveInbox(self.session)
        self.assertIn("připojuji", live.status())
        editor = AgentLine()
        editor.edit("č")
        def keys():
            live.relay_status(1, 1)
            yield ""
            live.relay_status(0, 1)
            live.error = "timeout"
            yield ""
            yield "\r"
        with patch("lib.agent_console.keyboard", return_value=nullcontext(keys().__next__)), patch("builtins.print") as output:
            self.assertEqual(editor.read(lambda: "green " if live.relays[0] else "plain "), "č")
        self.assertIn("green č", output.call_args_list[1].args[0])
        self.assertIn("plain č", output.call_args_list[2].args[0])
        self.assertIn("obnovuji spojení", live.status())
        live.close()
        self.assertEqual(live.status(), "Nostr OFF")

    def test_remote_history_keeps_actual_reply(self):
        history = [{"role": "assistant", "content": "sent"}]
        call = SimpleNamespace(name="nostr_reply", arguments={"message_id": 7, "text": "BTC 123"},
                               result='{"ok":true}')
        LiveInbox.remember_reply(history, SimpleNamespace(tool_calls=[call]), 7)
        self.assertEqual(history[-1]["content"], "BTC 123")

    def test_editor_backspace_history_and_wakeup(self):
        editor = AgentLine()
        for key in "zpráva\x7f\bva":
            editor.edit(key)
        self.assertEqual(editor.edit("\r"), "zpráva")
        editor.edit("up")
        editor.edit("left")
        editor.edit("\x7f")
        self.assertEqual(editor.text, "zpráa")
        wake = threading.Event()
        wake.set()
        with patch("lib.agent_console.keyboard", return_value=nullcontext(lambda: "")), patch("builtins.print"):
            self.assertIsNone(editor.read("You: ", wake))
        editor.edit("v")
        self.assertEqual(editor.edit("\n"), "zpráva")
        for key in "ae\u0301\b":
            editor.edit(key)
        self.assertEqual(editor.text, "a")
