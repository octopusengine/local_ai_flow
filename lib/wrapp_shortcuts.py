"""Use Chat presets in the current agent turn, without starting another model."""
from types import SimpleNamespace
import re

from cli_ollama import load_sc_catalog, resolve_sc_commands


ALIASES = {"short": "shorten", "cs": "en2cs", "en": "cs2en", "sum": "summarize"}
HOST = {"whisper", "voice", "say"}
ROUTES = {
    "db": ("db_read", "id"),
    "docs": ("docs_list", "source"), "help": ("docs_search", "query"),
    "faq": ("docs_search", "query"),
    "cat": ("read_file", "path"), "add": ("read_file", "path"),
    "files": ("list_files", "path"), "ls": ("list_files", "path"),
    "find": ("find_text", "query"), "url": ("web_fetch", "url"),
    "chunk": ("rag_search", "query"), "ask": ("rag_search", "query"),
    "img": ("inspect_image", "path"), "ocr": ("inspect_image", "path"),
    "ctx": ("session_info", None), "skill": ("skill_load", "name"),
    "skills": ("skill_list", None),
}


def shortcut_list(query: str = ""):
    term = query.strip().lower().lstrip("/")
    groups = {}
    aliases = dict(ALIASES)
    for key, entry in load_sc_catalog().items():
        if key != entry["sc"]:
            aliases[key] = entry["sc"]
        elif term in key:
            groups.setdefault(entry["kind"], []).append("/" + key)
    return {"catalog": groups, "aliases": {k: v for k, v in aliases.items() if term in k or term in v},
            "console": [c for c in ("/nostr", "/nostr last", "/nostr on", "/nostr off", "/nostr status") if term in c],
            "routes": {k: v[0] for k, v in ROUTES.items() if term in k},
            "documentation": ["/docs", "/docs SOURCE", "/help TOPIC", "/faq [TOPIC]"],
            "host": sorted(k for k in HOST if term in k)}


def shortcut_run(command: str, language: str = "cz"):
    """Return rules for this turn or an explicit call for the normal agent engine."""
    rest = command.strip()
    if not rest.startswith("/"):
        rest = "/" + rest
    names = []
    while match := re.match(r"^/([\w-]+)(?:\s+|$)", rest):
        key = match[1].casefold()
        rest = rest[match.end():].strip()
        if not names and key in HOST:
            return {"host": key, "input": rest}
        if not names and key in ROUTES:
            tool, arg = ROUTES[key]
            if not rest and key in {"docs", "help"}:
                return {"call_tool": "docs_sources", "arguments": {}, "mode": key}
            if not rest and key == "faq":
                return {"call_tool": "docs_list", "arguments": {"source": "faq"}, "mode": key}
            if not rest and key in {"ls", "files"}:
                rest = "."
            if bool(arg) != bool(rest):
                raise ValueError(f"/{key} expects " + (arg or "no argument"))
            args = {arg: rest} if arg else {}
            if key == "db":
                if not re.fullmatch(r"[0-9]{1,19}", rest) or not 1 <= int(rest) <= 2**63 - 1:
                    raise ValueError("Use /db ID with one positive integer ID.")
                args["id"] = int(rest)
            if key == "faq":
                args["source"] = "faq"
            if key == "ocr":
                args["question"] = "Transcribe all visible text verbatim."
            return {"call_tool": tool, "arguments": args, "mode": key}
        name = ALIASES.get(key, key)
        names.append(name)
        if key in {"cs", "en"} and rest.startswith("/"):
            names.pop()
            language = "cz" if key == "cs" else "en"
            continue
        if name in {"en2cs", "cs2en", "a2c", "e2c", "c2a"}:
            break
    if not names:
        raise ValueError("Expected /command [text].")
    commands, _ = resolve_sc_commands(SimpleNamespace(sc_commands=names, sc_language=language))
    instructions = [c.get("sc_" + language) or c["sc_en"] for c in commands]
    if not any(c.get("language_neutral") for c in commands):
        instructions.append({"cz": "Odpovídej česky.", "en": "Answer in English.",
                             "es": "Responde en español."}[language])
    return {"commands": [c["sc"] for c in commands], "instructions": instructions,
            "input": rest}
