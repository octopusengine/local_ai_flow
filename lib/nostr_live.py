"""Session-scoped Nostr receiver. Only the console thread dispatches agent turns."""
from contextlib import closing
import json
import sqlite3
import threading
import time

from . import nostr_mcp as mcp
from .wrapp_agent import ToolPolicy


class LiveInbox:
    def __init__(self, session):
        if session.policy is ToolPolicy.OBSERVE:
            raise ValueError("Nostr listening unavailable in observe mode.")
        policy = mcp._policy()
        mcp._require_enabled(policy)
        args = mcp._args(policy)
        mcp.cli_nostr.checked_secret(args)
        relays = mcp.cli_nostr.inbox_urls(args)
        if not relays:
            raise ValueError("No inbox relays configured.")
        self.relays = (0, len(relays))
        self.started = int(time.time())
        self.project = session.project_directory
        self.profile = args.user_profile.pub_key
        self.own = mcp.cli_nostr.friend_public_key(self.profile).hex().lower()
        self.db = args.db
        mcp.message_db.create_message_database(self.db)
        with closing(self.connect()) as db:
            self.cursor = db.execute("SELECT COALESCE(MAX(uid),0) FROM nostr_messages").fetchone()[0]
        self.cancel = threading.Event()
        self.wake = threading.Event()
        self.error = None
        self.histories = {}
        self.thread = threading.Thread(target=self.receive, name="james-nostr", daemon=True)

    def connect(self):
        return sqlite3.connect(self.db.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)

    def settings(self):
        policy = mcp._policy()
        mcp._require_enabled(policy)
        args = mcp._args(policy)
        if args.db != self.db or args.user_profile.pub_key != self.profile:
            raise ValueError("Nostr profile changed. Restart /nostr on.")
        return args, policy

    def relay_status(self, active, total):
        if active:
            self.error = None
        self.relays = (active, total)

    def status(self):
        if self.cancel.is_set():
            return "Nostr OFF"
        active, total = self.relays
        state = "naslouchá" if active else ("obnovuji spojení" if self.error else "připojuji se")
        status = f"Nostr ON — {state} | relé {active}/{total}"
        return f"{status} | {self.error}" if self.error else status

    def receive(self):
        delay = 1
        while not self.cancel.is_set():
            try:
                args, policy = self.settings()
                args.receive_cancel_event = self.cancel
                args.receive_wakeup = self.wake
                args.receive_status = self.relay_status
                args.suppress_wait_output = args.suppress_received_output = True
                args.sync_history = False
                args.msg_timeout = float(policy["max_receive_timeout"])
                try:
                    result = mcp.cli_nostr.receive_friend_messages(args)
                finally:
                    self.relay_status(0, self.relays[1])
                if result:
                    raise ValueError("No inbox relay available.")
                self.error = None
                delay = 1
                # Recover a missed signal, including a concurrent manual sync.
                self.wake.set()
            except Exception as exc:
                self.error = f"{type(exc).__name__}: {exc}"
                self.wake.set()
                self.cancel.wait(delay)
                delay = min(30, 2 * delay)

    def close(self):
        self.cancel.set()
        self.wake.set()
        if self.thread.ident is not None:
            self.thread.join()
        self.histories.clear()

    @staticmethod
    def remember_reply(history, run, uid):
        """Keep the text seen by the remote user instead of the console summary."""
        for call in reversed(run.tool_calls):
            if call.name != "nostr_reply" or call.arguments.get("message_id") != uid:
                continue
            try:
                result = json.loads(call.result)
            except ValueError:
                continue
            if isinstance(result, dict) and result.get("ok") and history[-1].get("role") == "assistant":
                history[-1]["content"] = call.arguments["text"]
                break

    def next_request(self):
        """Only new, signed inbound messages. Do not lose arrivals during an earlier reply."""
        self.wake.clear()
        with closing(self.connect()) as db:
            rows = db.execute("""
                SELECT m.uid, m.sender_pubkey, m.event_id FROM nostr_messages m
                WHERE m.uid > ? AND m.direction='received' AND lower(m.recipient_pubkey)=?
                  AND m.rumor_created_at >= ? AND m.handled_at IS NULL AND m.replied_at IS NULL
                  AND NOT EXISTS (SELECT 1 FROM nostr_messages old
                    WHERE old.uid < m.uid AND old.direction='received'
                    AND old.sender_pubkey=m.sender_pubkey AND old.recipient_pubkey=m.recipient_pubkey
                    AND old.rumor_id=m.rumor_id)
                ORDER BY m.uid LIMIT 32
            """, (self.cursor, self.own, self.started)).fetchall()
        for uid, sender, event in rows:
            self.settings()
            selected = mcp.pending_selection([{"id": uid}])
            self.cursor = uid
            if selected and selected[0][1] == event:
                self.wake.set()
                return sender, selected
        if len(rows) == 32:
            self.wake.set()
        return None
