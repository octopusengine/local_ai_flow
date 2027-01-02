"""Interactive execution of pending Nostr requests or one explicit replay."""
import json
import re
import unicodedata

from . import nostr_mcp
from .wrapp_agent import AgentTool, ToolPolicy


def execution_mode(prompt):
    text = unicodedata.normalize("NFD", prompt.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[,.!\s]+", " ", text).strip()
    text = text.removeprefix("$nostr ").removeprefix("prosim ").removesuffix(" prosim")
    if text == "/nostr":
        return "pending"
    if text == "/nostr last":
        return "last"
    # Match standalone commands only, not quoted examples, negations or coding tasks.
    words = text.split()
    verbs = {"proved", "vykonej", "zpracuj", "spust", "zopakuj"}
    allowed = verbs | {"nacti", "precti", "stahni", "zkontroluj", "a", "pak", "ji", "je",
                       "posledni", "nejnovejsi", "zpravu", "zpravy", "prikaz", "ukol",
                       "z", "na", "nostr", "nostru", "znova", "znovu", "opakovane", "i", "tu"}
    if not set(words) <= allowed or not verbs.intersection(words):
        return None
    nostr = bool({"nostr", "nostru"}.intersection(words)) or prompt.strip().casefold().startswith("$nostr ")
    if not nostr and {"prikaz", "ukol"}.intersection(words):
        return None
    if {"posledni", "nejnovejsi"}.intersection(words):
        return "last"
    if nostr and {"nacti", "precti", "stahni"}.intersection(words):
        return "pending_first"
    return None


def prepare_execution(tools, mode, policy):
    """Freeze the selected IDs before any outgoing reply changes the live queue."""
    if policy is ToolPolicy.OBSERVE:
        raise ValueError("Nostr execution unavailable in observe mode.")
    sync = json.loads(tools["nostr_sync"].function())
    if not sync.get("ok"):
        raise ValueError("Nostr synchronization failed.")
    selected = []
    if mode in {"pending", "pending_first"}:
        queue = json.loads(tools["nostr_list_messages"].function())
        selected = nostr_mcp.pending_selection(queue["messages"])
        if not selected and mode == "pending":
            return []
    if not selected:
        selection = nostr_mcp.latest_request()
        if selection is None:
            raise ValueError("Nostr: no incoming message from a configured friend for this profile.")
        selection[0]["execution_requested"] = True
        selected = [selection]
    return bind_selection(tools, selected)


def bind_selection(tools, selected):
    """Scope message tools to the verified events selected for one model turn."""
    records = {record["id"]: record for record, _ in selected}
    events = {record["id"]: event for record, event in selected}
    marked = set()
    attempted = set()

    def check(message_id):
        if type(message_id) is not int or message_id not in records:
            raise ValueError("Only selected Nostr messages are authorized for this turn.")

    def listed(limit=None, pending_only=True):
        items = [r for uid, r in records.items() if not pending_only or uid not in marked]
        return json.dumps({"messages": items[:limit], "has_more": len(items[:limit]) < len(items)}, ensure_ascii=False)

    def detail(message_id):
        check(message_id)
        return json.dumps({"message": records[message_id]}, ensure_ascii=False)

    def mark(message_id, report):
        check(message_id)
        result = nostr_mcp.nostr_mark_handled(message_id, report, selected_event=events[message_id])
        marked.add(message_id)
        return json.dumps(result)

    def reply(message_id, text):
        check(message_id)
        if message_id in attempted:
            return "Reply already attempted in this turn. Do not retry."
        if message_id not in marked:
            raise ValueError("Record this execution's outcome before replying.")
        attempted.add(message_id)
        return json.dumps(nostr_mcp.nostr_reply(message_id, text, selected_event=events[message_id],
                                                allow_repeat=bool(records[message_id].get("execution_requested"))))

    for name, function in (("nostr_list_messages", listed), ("nostr_get_message", detail),
                           ("nostr_mark_handled", mark), ("nostr_reply", reply)):
        tools[name] = AgentTool(name, function, tools[name].safety)
    return list(records.values())
