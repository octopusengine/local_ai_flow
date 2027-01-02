"""Project data inspection and guarded specialist tools for Super agent 27."""
import csv
from functools import wraps
import io
import json
import sqlite3

from .wrapp_vector import search_text
from pathlib import Path
import xml.etree.ElementTree as ET

from .wrapp_agent import AgentTool, ToolPolicy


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


def confirmed(tool, policy):
    @wraps(tool.function)
    def invoke(**kwargs):
        if policy is ToolPolicy.OBSERVE:
            return "Action unavailable in observe mode."
        args = json.dumps(kwargs, ensure_ascii=True)
        try:
            accepted = input(f"Allow {tool.name} {args}? [y/N] ").strip().lower() == "y"
        except (EOFError, KeyboardInterrupt):
            accepted = False
        return tool.function(**kwargs) if accepted else "Action declined. Do not retry."
    return AgentTool(tool.name, invoke, tool.safety)


def add_super_tools(tools, scope, policy, rag_profile=None):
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
    for name in ("hardware_run_action", "nostr_sync", "nostr_mark_handled",
                 "nostr_reply", "nostr_send_friend", "nostr_list_relays"):
        tools[name] = confirmed(tools[name], policy)

