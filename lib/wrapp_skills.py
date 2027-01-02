"""Local, declarative James skills. Never execute files from a skill package."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / "skills"
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _file(name, relative):
    if not isinstance(name, str) or not NAME.fullmatch(name) or len(name) > 64:
        raise ValueError("Invalid skill name.")
    folder = ROOT / name
    path = folder / relative
    if folder.resolve() != folder or path.resolve() != path or not path.is_file():
        raise ValueError(f"Missing or linked skill file: {name}/{relative}")
    if path.stat().st_size > 65536:
        raise ValueError("Skill files may contain at most 64 KiB.")
    return path


def _metadata(name):
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("Skills require PyYAML from requirements.txt.") from exc
    with _file(name, "SKILL.md").open(encoding="utf-8-sig") as source:
        if source.readline().strip() != "---":
            raise ValueError("Missing YAML header.")
        lines = []
        for line in source:
            if line.rstrip() == "---":
                break
            lines.append(line)
        else:
            raise ValueError("Unclosed YAML header.")
        try:
            data = yaml.safe_load("".join(lines))
        except yaml.YAMLError as exc:
            raise ValueError("Invalid YAML header.") from exc
        if not isinstance(data, dict) or data.get("name") != name:
            raise ValueError("Skill name must match the directory.")
        desc = data.get("description")
        if not isinstance(desc, str) or not desc.strip() or len(desc) > 1024:
            raise ValueError("Expected a description of 1-1024 characters.")
        return data, len(lines) + 2


def skill_list():
    skills, errors = [], {}
    for path in sorted(ROOT.glob("*/SKILL.md")):
        name = path.parent.name
        try:
            data, _ = _metadata(name)
            skills.append(dict(name=name, description=data["description"].strip()))
        except (OSError, ValueError) as exc:
            errors[name] = str(exc)
    return {"skills": skills, "errors": errors}


def skill_load(name: str, available):
    data, skip = _metadata(name)
    metadata = data.get("metadata") or {}
    if not isinstance(metadata, dict):
        raise ValueError("Expected a metadata mapping.")
    required = data.get("tools", metadata.get("tools", data.get("allowed-tools", [])))
    if isinstance(required, str):
        required = required.split()
    shortcuts = data.get("shortcuts", metadata.get("shortcuts", []))
    for items in (required, shortcuts):
        if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
            raise ValueError("Expected lists of tool and shortcut names.")
    body = _file(name, "SKILL.md").read_text(encoding="utf-8-sig").splitlines()[skip:]
    instructions = "\n".join(body).strip()
    if not instructions:
        raise ValueError("Empty skill instructions.")
    return dict(name=name, instructions=instructions, shortcuts=shortcuts,
                unavailable_tools=sorted(set(required).difference(available)))


def skill_read(name: str, path: str):
    parts = path.replace("\\", "/").split("/")
    if (len(parts) < 2 or parts[0] not in {"references", "templates", "assets"}
            or any(p in {"", ".", ".."} or ":" in p for p in parts)):
        raise ValueError("Choose a local file under references/, templates/ or assets/.")
    text = _file(name, Path(*parts)).read_text(encoding="utf-8-sig")
    if "\x00" in text:
        raise ValueError("Expected a UTF-8 text resource.")
    return {"name": name, "path": path, "content": text}
