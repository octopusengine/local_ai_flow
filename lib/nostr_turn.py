"""Explicit interactive execution of the last verified Nostr request."""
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
    """Synchronize once and bind any replay permission to one event for this turn."""
    if policy is ToolPolicy.OBSERVE:
        raise ValueError("Nostr execution unavailable in observe mode.")
    sync = json.loads(tools["nostr_sync"].function())
    if not sync.get("ok"):
        raise ValueError("Nostr synchronization failed.")
    if mode == "pending_first":
        queue = json.loads(tools["nostr_list_messages"].function())
        if queue["messages"]:
            return queue["messages"]
    selection = nostr_mcp.latest_request()
    if selection is None:
        raise ValueError("Nostr: no incoming message from a configured friend for this profile.")
    record, event = selection
    record["execution_requested"] = True
    marked = False
    attempted = False

    def check(message_id):
        if type(message_id) is not int or message_id != record["id"]:
            raise ValueError("Only the selected Nostr message is authorized for this turn.")

    def listed(limit=None, pending_only=True):
        return json.dumps({"messages": [record], "has_more": False, "selection": "last"}, ensure_ascii=False)

    def detail(message_id):
        check(message_id)
        return json.dumps({"message": record}, ensure_ascii=False)

    def mark(message_id, report):
        nonlocal marked
        check(message_id)
        result = nostr_mcp.nostr_mark_handled(message_id, report, selected_event=event)
        marked = True
        return json.dumps(result)

    def reply(message_id, text):
        nonlocal attempted
        check(message_id)
        if attempted:
            return "Reply already attempted in this turn. Do not retry."
        if not marked:
            raise ValueError("Record this execution's outcome before replying.")
        attempted = True
        return json.dumps(nostr_mcp.nostr_reply(message_id, text, selected_event=event))

    for name, function in (("nostr_list_messages", listed), ("nostr_get_message", detail),
                           ("nostr_mark_handled", mark), ("nostr_reply", reply)):
        tools[name] = AgentTool(name, function, tools[name].safety)
    return [record]
