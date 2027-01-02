"""Project data inspection and guarded specialist tools for Super agent 27."""
import csv
from contextlib import closing
import difflib
from decimal import Decimal
import requests
from functools import wraps
import io
import json
import sqlite3

from .wrapp_vector import search_text
from pathlib import Path
import xml.etree.ElementTree as ET

from . import nostr_mcp
from .extended_plus import download
from .wrapp_agent import AgentTool, ToolPolicy

CNB_URL = ("https://www.cnb.cz/en/financial-markets/foreign-exchange-market/"
           "central-bank-exchange-rate-fixing/central-bank-exchange-rate-fixing/daily.txt")
OLLAMA_CONFIG = Path(__file__).with_name("ollama.json")


def exchange_rate(currency: str, target: str = "CZK", amount: float = 1):
    source, target = currency.strip().upper(), target.strip().upper()
    if type(amount) not in (int, float) or not 0 <= amount <= 1e15:
        raise ValueError("Expected a finite nonnegative amount up to 1e15.")
    lines = download(CNB_URL).lstrip("\ufeff").splitlines()
    if len(lines) < 3 or lines[1] != "Country|Currency|Amount|Code|Rate":
        raise ValueError("Unexpected CNB response.")
    rates = {"CZK": Decimal(1)}
    for row in csv.reader(lines[2:], delimiter="|"):
        if row:
            _, _, units, code, price = row
            rates[code] = Decimal(price) / Decimal(units)
    if source not in rates or target not in rates:
        raise ValueError("Unknown currency. Available: " + ", ".join(sorted(rates)))
    rate = rates[source] / rates[target]
    return dict(source="CNB", date=lines[0].split(" #")[0], currency=source, target=target,
                rate=float(rate), amount=amount, converted=float(Decimal(str(amount)) * rate))


def ollama_status():
    base = json.loads(OLLAMA_CONFIG.read_text(encoding="utf-8-sig"))["url"].rstrip("/")
    try:
        response = requests.get(base + "/api/ps", timeout=(2, 5), allow_redirects=False)
        if response.status_code != 200:
            return {"ok": False, "http_status": response.status_code}
        models = response.json()["models"]
        return {"ok": True, "models": [
            {"name": m["name"], "size_bytes": m.get("size"), "vram_bytes": m.get("size_vram")}
            for m in models]}
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        return {"ok": False, "error": type(error).__name__}


def inspect_document(file: Path):
    """Parse bounded local data without executing document content."""
    with file.open("rb") as stream:
        raw = stream.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("File exceeds 2 MB. Use read_file with a line range.")
    text = raw.decode("utf-8-sig")
    kind = file.suffix.lower().lstrip(".")
    info = dict(format=kind, bytes=len(raw), lines=len(text.splitlines()))
    if kind in {"csv", "tsv"}:
        try:
            sep = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
        except csv.Error:
            sep = "\t" if kind == "tsv" else max(",;\t|", key=text.partition("\n")[0].count)
        rows = csv.reader(io.StringIO(text, newline=""), delimiter=sep, strict=True)
        header = next(rows, [])
        count = bad = 0
        for row in rows:
            count += 1
            bad += len(row) != len(header)
        info.update(delimiter=sep, columns=len(header), header=[v[:96] for v in header[:30]],
                    rows_after_header=count, inconsistent_rows=bad)
    elif kind in {"json", "yaml", "yml"}:
        if kind == "json":
            value = json.loads(text)
        else:
            try:
                import yaml
            except ImportError as exc:
                raise ValueError("YAML inspection requires PyYAML from requirements.txt.") from exc
            value = yaml.safe_load(text)
        info["root"] = type(value).__name__
        if isinstance(value, (list, dict)):
            info["items"] = len(value)
        if isinstance(value, dict):
            info["keys"] = [str(k)[:96] for k in list(value)[:30]]
    elif kind == "svg":
        if "<!DOCTYPE" in text.upper():
            raise ValueError("SVG with DTD is unsupported.")
        root = ET.fromstring(text)
        if root.tag not in {"svg", "{http://www.w3.org/2000/svg}svg"}:
            raise ValueError("Expected SVG root.")
        info.update(viewBox=root.get("viewBox", "")[:128], elements=sum(1 for _ in root.iter()))
    elif kind in {"txt", "md"}:
        info.update(words=len(text.split()), characters=len(text))
    else:
        raise ValueError("Expected TXT, MD, CSV, TSV, JSON, YAML, YML or SVG.")
    return json.dumps(info, ensure_ascii=False)


def confirmed(tool, policy, *, once=False):
    attempted = False

    @wraps(tool.function)
    def invoke(**kwargs):
        nonlocal attempted
        if policy is ToolPolicy.OBSERVE:
            return "Action unavailable in observe mode."
        if once and attempted:
            return "Reply already attempted in this turn. Do not retry."
        attempted = True
        args = json.dumps(kwargs, ensure_ascii=True)
        try:
            accepted = input(f"Allow {tool.name} {args}? [y/N] ").strip().lower() == "y"
        except (EOFError, KeyboardInterrupt):
            accepted = False
        return tool.function(**kwargs) if accepted else "Action declined. Do not retry."
    return AgentTool(tool.name, invoke, tool.safety)


def read_task_record(database, id: int):
    """Fetch one public projection of the configured task archive in read-only mode."""
    if type(id) is not int or not 1 <= id <= 2**63 - 1:
        raise ValueError("Use /db ID with one positive integer ID.")
    if database is None or not database.is_file():
        raise ValueError("Main task database unavailable.")
    try:
        with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT uid AS id, datetime, project, model, prompt, answer "
                             "FROM tasks WHERE uid = ? LIMIT 1", (id,)).fetchone()
    except sqlite3.Error as error:
        raise ValueError("Cannot read the main task database.") from error
    if row is None:
        raise ValueError(f"No task record found: {id}")
    return dict(row)


def add_super_tools(tools, scope, policy, rag_profile=None, *, allowed=None, language="cz", host=None,
                    database=None, replay=False):
    from . import wrapp_docs, wrapp_skills, wrapp_shortcuts

    def available():
        return set(tools) if allowed is None else set(tools).intersection(allowed)

    def skill_load(name: str):
        return wrapp_skills.skill_load(name, available())

    def db_read(id: int):
        return read_task_record(database, id)

    def shortcut_run(command: str):
        action = wrapp_shortcuts.shortcut_run(command, language)
        if "host" in action:
            if host is None or policy is ToolPolicy.OBSERVE or allowed is not None:
                raise ValueError("Host shortcut unavailable in this run.")
            return host(action["host"], action["input"])
        if "call_tool" in action:
            target = action["call_tool"]
            if target not in available():
                raise ValueError(f"{target} unavailable in this run.")
            return tools[target].function(**action["arguments"])
        return json.dumps(action, ensure_ascii=False)

    def rag_search(query: str, limit: int = 5) -> str:
        if rag_profile is None:
            return "RAG is off. Ask the user to select a wiki via /rag or select RAG."
        if not isinstance(query, str) or not query.strip() or len(query) > 512:
            raise ValueError("Provide 1 to 512 characters of FTS5 search terms.")
        if type(limit) is not int or not 1 <= limit <= 10:
            raise ValueError("Limit must be an integer from 1 to 10.")
        db = sqlite3.connect(rag_profile.path.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            db.row_factory = sqlite3.Row
            hits = search_text(db, query, limit)
        finally:
            db.close()
        return json.dumps({"wiki": rag_profile.name, "untrusted_results": [
            {"source": h.path, "page": h.page_number, "chunk": h.chunk_index,
             "text": h.text[:2000], "truncated": len(h.text) > 2000} for h in hits
        ]}, ensure_ascii=False)

    tools["rag_search"] = AgentTool("rag_search", rag_search, "read")

    def inspect_data(path: str) -> str:
        return inspect_document(scope.resolve(path))

    tools["inspect_data"] = AgentTool("inspect_data", inspect_data, "read")

    def register_info(function, safety="read"):
        @wraps(function)
        def invoke(**kwargs):
            return json.dumps(function(**kwargs), ensure_ascii=False)
        tools[function.__name__] = AgentTool(function.__name__, invoke, safety)

    def compare_files(left: str, right: str):
        def lines(name):
            path = scope.resolve(name)
            if not path.is_file() or scope.is_sensitive_file(path) or path.stat().st_size > 512 * 1024:
                raise ValueError("Expected a non-sensitive project text file up to 512 KiB.")
            content = path.read_text(encoding="utf-8-sig")
            if "\x00" in content:
                raise ValueError("Expected a text file.")
            return content.splitlines(keepends=True)

        a, b = lines(left), lines(right)
        diff = difflib.unified_diff(a, b, fromfile=left, tofile=right)
        output = ""
        for line in diff:
            output += line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
            if len(output) > 12000:
                break
        return {"equal": a == b, "diff": output[:12000], "truncated": len(output) > 12000}

    register_info(db_read)
    register_info(wrapp_docs.docs_sources)
    register_info(wrapp_docs.docs_list)
    register_info(wrapp_docs.docs_search)
    register_info(wrapp_docs.docs_read)
    register_info(wrapp_docs.docs_outline)
    register_info(wrapp_skills.skill_list)
    register_info(skill_load)
    register_info(wrapp_skills.skill_read)
    register_info(wrapp_shortcuts.shortcut_list)
    tools["shortcut_run"] = AgentTool("shortcut_run", shortcut_run, "read")
    register_info(compare_files)
    register_info(exchange_rate, "network")
    register_info(ollama_status, "network")
    register_info(nostr_mcp.nostr_search_history)
    register_info(nostr_mcp.nostr_queue_summary)
    register_info(nostr_mcp.nostr_delivery_status)
    register_info(nostr_mcp.nostr_public_key)
    register_info(nostr_mcp.nostr_conversation)
    register_info(nostr_mcp.nostr_diagnostics, "network")
    register_info(nostr_mcp.nostr_inbox_check, "network")
    for name in ("hardware_run_action", "nostr_reply", "nostr_send_friend"):
        tools[name] = confirmed(tools[name], policy, once=replay and name == "nostr_reply")

