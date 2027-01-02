"""Read-only James documentation, independent of the selected project and wiki."""
import json
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "agent" / "documentation.json"
EXTENSIONS = {".md", ".txt", ".json"}
PRIVATE = re.compile(r"(^|[._-])(secrets?|credentials?|passwords?|tokens?|private[-_]?keys?|"
                     r"api[-_]?keys?|nsec|id_rsa|id_ed25519|config|settings|profiles|friends)([._-]|$)", re.I)
SECRET = re.compile(r"nsec1[a-z0-9]{50}|-----BEGIN [^-]*PRIVATE KEY|\bsk-[\w-]{20,}|"
                    r"""["']?(?:password|private_key|api_key|access_token|secret)["']?\s*[:=]\s*["'][^"']+["']""", re.I)


def _safe(path):
    info = path.lstat()
    return (not path.name.startswith(".") and not PRIVATE.search(path.name)
            and not stat.S_ISLNK(info.st_mode)
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            and path.resolve() == path)


def _sources():
    config = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    if config.get("enabled") is not True:
        raise ValueError("Documentation is disabled.")
    extensions = set(config["extensions"])
    size = config["max_file_size"]
    if not extensions <= EXTENSIONS or type(size) is not int or not 1 <= size <= 524288:
        raise ValueError("Invalid documentation extensions or file size (maximum 524288).")
    sources = {}
    for item in config["sources"]:
        name, relative = item["name"], item["path"]
        parts = relative.replace("\\", "/").split("/")
        if (not re.fullmatch("[a-z0-9_-]+", name) or name in sources
                or ("files" in item and not isinstance(item["files"], list))
                or any(p in {"", ".", ".."} or ":" in p for p in parts)):
            raise ValueError("Invalid documentation source.")
        folder = ROOT
        try:
            for part in parts:
                folder = folder / part
                if not _safe(folder) or not folder.is_dir():
                    raise ValueError("Unsafe documentation source.")
        except OSError:
            continue
        sources[name] = (folder, item, extensions, size)
    return sources


def _files(source):
    sources = _sources()
    if source and source not in sources:
        raise ValueError("Unknown documentation source. Use docs_sources.")
    for name, (root, item, extensions, size) in sources.items():
        if source and name != source:
            continue
        folders = [root]
        while folders:
            for path in sorted(folders.pop().iterdir()):
                try:
                    if not _safe(path):
                        continue
                    if path.is_dir() and item.get("recursive") is True:
                        folders.append(path)
                    if not path.is_file() or path.suffix.lower() not in extensions:
                        continue
                    rel = path.relative_to(root).as_posix()
                    if "files" in item and rel not in item["files"]:
                        continue
                    info = path.stat()
                    if info.st_nlink == 1 and info.st_size <= size:
                        yield name, rel, path, size
                except OSError:
                    continue


def _text(path, size):
    with path.open("rb") as f:
        raw = f.read(size + 1)
    if len(raw) > size:
        raise ValueError("Document too large.")
    text = raw.decode("utf-8-sig")
    if "\x00" in text or SECRET.search(text):
        raise ValueError("Document unavailable.")
    return text


def _document(source, path):
    if source:
        for _, rel, file, size in _files(source):
            if rel == path:
                return _text(file, size)
    raise ValueError("Unknown document. Use the exact source and path from docs_list.")


def _number(value, low=1, high=1000000):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"Expected an integer from {low} to {high}.")
    return value


def docs_sources():
    return {"sources": [{"name": name, "recursive": item.get("recursive") is True,
                         "extensions": sorted(ext), "max_bytes": size}
                        for name, (_, item, ext, size) in _sources().items()]}


def docs_list(source: str, offset: int = 0):
    _number(offset, 0)
    if not source:
        raise ValueError("Choose a source.")
    files = []
    for _, rel, path, size in _files(source):
        try:
            _text(path, size)
        except (OSError, ValueError):
            continue
        files.append(rel)
        if len(files) > offset + 100:
            break
    return dict(source=source, files=files[offset:offset+100], has_more=len(files) > offset+100)


def docs_search(query: str, source: str = "", limit: int = 10):
    _number(limit, 1, 20)
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 160:
        raise ValueError("Enter 1-160 characters of literal text.")
    needle = query.strip().casefold()
    hits = []
    for name, rel, path, size in _files(source):
        try:
            lines = _text(path, size).splitlines()
        except (OSError, ValueError):
            continue
        for number, line in enumerate(lines, 1):
            pos = line.casefold().find(needle)
            if pos >= 0:
                # Rank command definitions ahead of incidental mentions and example queries.
                prefix = line[:pos].strip()
                definition = prefix in {"**", "`", "- `"} or re.fullmatch(r"\| \d+ \| `", prefix)
                priority = (not definition, needle not in rel.casefold(),
                            not line.startswith("#"), line.startswith("/help "), len(line))
                hits.append((priority, dict(source=name, path=rel, line=number,
                                             excerpt=line[max(0, pos-90):pos+len(needle)+120])))
    hits.sort(key=lambda hit: hit[0])
    return {"matches": len(hits), "results": [hit for _, hit in hits[:limit]]}


def docs_read(source: str, path: str, start_line: int = 1, end_line: int | None = None):
    _number(start_line)
    lines = _document(source, path).splitlines()
    end = len(lines) if end_line is None else min(len(lines), _number(end_line, start_line))
    if start_line > max(1, len(lines)):
        raise ValueError("Start is beyond the document.")
    output = []
    used = 0
    for line in lines[start_line-1:end]:
        if used + len(line) > 9000 and output:
            break
        output.append(line[:9000])
        used += len(line) + 1
    last = start_line + len(output) - 1
    return dict(source=source, path=path, start_line=start_line, end_line=last, total_lines=len(lines),
                text="\n".join(output), truncated=last < end or any(len(s) > 9000 for s in lines[start_line-1:last]))


def docs_outline(source: str, path: str):
    text = _document(source, path)
    items = []
    if path.lower().endswith(".json"):
        data = json.loads(text)
        for key, value in (data.items() if isinstance(data, dict) else [("$", data)]):
            items.append(dict(key=key, type=type(value).__name__,
                              count=len(value) if isinstance(value, (list, dict)) else None))
    else:
        fence = None
        for number, line in enumerate(text.splitlines(), 1):
            marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
            if marker and not fence:
                fence = marker[1]
            elif fence and line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
            elif not fence and (heading := re.match(r"^ {0,3}(#{1,6})\s+(.+)", line)):
                items.append(dict(line=number, level=len(heading[1]), title=heading[2][:160]))
    return dict(source=source, path=path, outline=items[:60], has_more=len(items)>60)
