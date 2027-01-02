"""Reusable local Ollama agent engine and project-scoped file tools.

``assistant/tools`` intentionally contains only declarative tool data.  This
module binds that data to implementations that are constrained to one active
project directory, so both the CLI and a future Cowork UI use the same rules.
"""

from __future__ import annotations

import atexit
import asyncio
import base64
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import fnmatch
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import inspect
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import re
from typing import Callable, Iterable
from urllib.parse import urlparse
import threading
import webbrowser

import requests
from lib.wrapp_log import log_event

from lib import hw_mcp
from lib import nostr_mcp
from lib import wrapp_services
from lib.wrapp_ollama import INTEGER_OPTIONS, OPTION_NAMES, THINKING_LEVELS, ollama_api


DEFAULT_MAX_STEPS = 32
DEFAULT_PYTHON_TIMEOUT_SECONDS = 30
MAX_PYTHON_TIMEOUT_SECONDS = 120
MAX_PYTHON_REPORT_CHARACTERS = 12_000
REVIEW_MAX_STEPS = 8
MAX_SEARCH_FILE_BYTES = 1_000_000
MAX_SEARCHED_FILES = 2_000
SEARCH_EXCLUDED_DIRECTORIES = {".git", ".venv", "venv", "__pycache__", "node_modules"}
SENSITIVE_FILE_PREFIXES = (".env",)
UNIFIED_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
LOCAL_WEB_HOSTS = {"127.0.0.1", "localhost", "::1"}
WEB_BROWSER_COMMANDS = ("msedge", "google-chrome", "chrome", "chromium", "chromium-browser", "firefox")
INCOMPLETE_FINAL_RE = re.compile(
    r"\b(?:napíšu|vytvořím|ověřím|spustím|přidám|upravím|implementuji|"
    r"i(?:'ll| will)|i need to|let me|next(?:,| i))\b",
    re.IGNORECASE,
)
RAW_UNEXECUTED_PATCH_RE = re.compile(r'^\s*\{\s*"path"\s*:\s*"[^"]+".*?"patch"\s*:\s*"\*\*\* Begin Patch', re.DOTALL)
SESSION_INFO_REQUEST_RE = re.compile(r"\b(?:session|seanc\w*|modelu?|jak dlouho|doba|trv\w*|metadata|runtime)\b", re.IGNORECASE)
AUTO_CONTINUE_PROMPT = (
    "Continue the task now. Your previous reply described unfinished work in the future. "
    "Do not return another plan: use the necessary tools, verify the result when practical, "
    "and give a final answer only after the requested work is complete."
)
RAW_TOOL_CONTINUE_PROMPT = (
    "Your previous response looks like an unexecuted apply_patch payload. Do not print tool JSON or a patch as text. "
    "Call the appropriate tool now, then verify the result and give a normal final answer."
)
REVIEW_SYSTEM_PROMPT = """You are a read-only reviewer for a local coding-agent run.
Inspect the supplied artifacts and the reported tool/test output. You may use
only the provided read-only tools. If artifacts or tool evidence are missing,
use list_files and read_file to check the requested output before concluding
that it cannot be verified. Distinguish file inspection from code execution;
do not require playback or execution when the task excludes them.
Never write files, apply patches, start
servers, run commands, or suggest that you performed a modification. Return a
concise verdict headed PASS, ISSUES, or INCONCLUSIVE, with concrete evidence
and next steps when needed."""
REVIEW_TOOL_NAMES = frozenset({"list_files", "read_file", "find_text", "file_info", "python_runtime_info", "web_runtime_info", "browser_test"})


def load_vision_model(path: Path) -> str | None:
    """Load an optional explicit vision model from the shared agent config."""
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict):
        raise ValueError(f"{path.name} must contain a JSON object.")
    value = config.get("vision_model")
    if value is not None and (not isinstance(value, str) or not value.strip()):
        raise ValueError(f"'vision_model' must be non-empty text or null in {path.name}.")
    return value.strip() if value is not None else None


def load_max_steps(path: Path) -> int:
    """Reload the per-request loop limit; old config files keep the default."""
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise ValueError(f"Cannot read step limit from {path.name}: {error}") from error
    if not isinstance(config, dict):
        raise ValueError(f"{path.name} must contain a JSON object.")
    value = config.get("max_steps", DEFAULT_MAX_STEPS)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"'max_steps' must be a positive whole number in {path.name}.")
    return value


def resolve_agent_options(default_options: dict[str, object], overrides: object) -> dict[str, int | float]:
    """Validate Code-specific Ollama overrides and merge them over common defaults."""
    if not isinstance(overrides, dict):
        raise ValueError("'options' must be a JSON object in cli_agent.json.")
    unknown = sorted(set(overrides).difference(OPTION_NAMES))
    if unknown:
        raise ValueError(f"Unsupported Code option(s) in cli_agent.json: {', '.join(unknown)}")
    parsed: dict[str, int | float] = {}
    for name, value in overrides.items():
        if name in INTEGER_OPTIONS:
            valid = isinstance(value, int) and not isinstance(value, bool)
        else:
            valid = isinstance(value, (int, float)) and not isinstance(value, bool)
        if not valid:
            raise ValueError(f"Code option '{name}' in cli_agent.json must be a number.")
        parsed[name] = value
    return dict(default_options) | parsed


def session_info_requested(prompt: str) -> bool:
    """Return whether a user explicitly asks for runtime/session metadata."""
    return bool(SESSION_INFO_REQUEST_RE.search(prompt))


def session_info_context(info: str) -> str:
    """Format current metadata as trustworthy task-local evidence for the model."""
    return (
        "The user requested session/runtime metadata for this task. Use the following values exactly; "
        "do not invent a different model or duration. You may still call session_info later for an updated elapsed time.\n\n"
        + info
    )


class _QuietHTTPRequestHandler(SimpleHTTPRequestHandler):
    """Serve project files without mixing every HTTP request into agent output."""

    def log_message(self, _format: str, *_args: object) -> None:
        return


@dataclass
class _ProjectWebServer:
    directory: Path
    server: ThreadingHTTPServer
    thread: threading.Thread

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}/"


_WEB_SERVERS: dict[int, _ProjectWebServer] = {}
_WEB_SERVERS_LOCK = threading.Lock()


def shutdown_web_servers() -> None:
    """Stop all local servers created by this agent process."""
    with _WEB_SERVERS_LOCK:
        running_servers = list(_WEB_SERVERS.values())
        _WEB_SERVERS.clear()
    for item in running_servers:
        item.server.shutdown()
        item.server.server_close()


atexit.register(shutdown_web_servers)


def _start_web_server(directory: Path, port: int) -> _ProjectWebServer:
    """Start or reuse one daemonized localhost server for a project directory."""
    with _WEB_SERVERS_LOCK:
        for item in _WEB_SERVERS.values():
            if item.directory == directory and (port == 0 or item.server.server_address[1] == port):
                return item
        if port and port in _WEB_SERVERS:
            raise ValueError(f"Localhost port {port} is already used by another agent project server.")
        handler = partial(_QuietHTTPRequestHandler, directory=str(directory))
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), handler)
        except OSError as error:
            raise ValueError(f"Could not start a localhost server: {error}") from error
        thread = threading.Thread(target=server.serve_forever, name="agent-project-server", daemon=True)
        item = _ProjectWebServer(directory, server, thread)
        _WEB_SERVERS[server.server_address[1]] = item
        thread.start()
        return item


def _registered_local_server(url: str) -> _ProjectWebServer:
    """Validate that a URL belongs to a server explicitly started by this agent."""
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError as error:
        raise ValueError("browser_test URL must contain a valid localhost port.") from error
    if parsed.scheme != "http" or parsed.hostname not in LOCAL_WEB_HOSTS or port is None:
        raise ValueError("browser_test accepts only an http://localhost URL returned by serve_project.")
    with _WEB_SERVERS_LOCK:
        server = _WEB_SERVERS.get(port)
    if server is None:
        raise ValueError("browser_test URL was not started by serve_project in this agent process.")
    return server


def _web_browser_paths() -> dict[str, str]:
    """Return PATH-visible and standard Windows browser paths without launching them."""
    found: dict[str, str] = {}
    for command in WEB_BROWSER_COMMANDS:
        path = shutil.which(command)
        if path:
            found[command] = path
    if os.name == "nt":
        windows_locations = {
            "msedge": ("Microsoft", "Edge", "Application", "msedge.exe"),
            "google-chrome": ("Google", "Chrome", "Application", "chrome.exe"),
        }
        roots = [Path(value) for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if (value := os.environ.get(name))]
        for command, parts in windows_locations.items():
            if command in found:
                continue
            candidate = next((root.joinpath(*parts) for root in roots if root.joinpath(*parts).is_file()), None)
            if candidate is not None:
                found[command] = str(candidate)
    return found


AGENT_SYSTEM_PROMPT_PATH = Path(__file__).resolve().parents[1] / "agent" / "cowork_coding.md"
VISION_SYSTEM_PROMPT_PATH = AGENT_SYSTEM_PROMPT_PATH.with_name("vision_inspection.md")


def load_system_prompt(path: Path = AGENT_SYSTEM_PROMPT_PATH) -> str:
    """Load the shared coding-agent instructions from the editable agent directory."""

    try:
        prompt = path.read_text(encoding="utf-8-sig").strip()
    except OSError as error:
        raise ValueError(f"Cannot read agent system prompt {path}: {error}") from error
    if not prompt:
        raise ValueError(f"Agent system prompt is empty: {path}")
    return prompt


SYSTEM_PROMPT = load_system_prompt()


class ToolPolicy(str, Enum):
    """Approval policy for tools which can change the active project."""

    OBSERVE = "observe"
    DRAFT = "draft"
    CODE = "code"


class ProjectToolScope:
    """Resolve file paths safely below one project directory."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        if not self.root.is_dir():
            raise ValueError(f"Project directory does not exist: {self.root}")

    def resolve(self, path: str) -> Path:
        """Return a project-relative path, refusing absolute and escaping paths."""
        candidate = Path(path)
        if candidate.is_absolute():
            raise ValueError("Absolute paths are not allowed.")
        resolved = (self.root / candidate).resolve()
        try:
            resolved.relative_to(self.root)
        except ValueError as error:
            raise ValueError("Path must stay inside the active project.") from error
        return resolved

    @staticmethod
    def is_sensitive_file(path: Path) -> bool:
        """Return whether a project file conventionally stores local secrets."""

        return path.name.casefold().startswith(SENSITIVE_FILE_PREFIXES)

    def display_path(self, path: Path) -> str:
        """Return the stable project-relative representation of a resolved path."""
        return path.relative_to(self.root).as_posix() or "."


Confirm = Callable[[str], bool]
ToolFunction = Callable[..., object]


def compact_tool_result_for_context(result: str) -> str:
    """Keep valid JSON tool data semantically intact while removing display whitespace.

    The original result remains in ``AgentRun`` and is sent to terminal
    callbacks. This compact representation is only for the next model call,
    where indentation and line breaks consume unnecessary context tokens.
    """

    try:
        value = json.loads(result)
    except (TypeError, json.JSONDecodeError):
        return result
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


@dataclass(frozen=True)
class ImageInspection:
    path: str
    data: str
    question: str


@dataclass(frozen=True)
class AgentTool:
    """One model-visible tool and its local implementation."""

    name: str
    function: ToolFunction
    safety: str


@dataclass
class AgentToolCall:
    """A compact record of a single tool call in an agent run."""

    step: int
    name: str
    arguments: dict[str, object]
    status: str
    result: str


@dataclass
class AgentRun:
    """In-memory record of one request and the model's tool activity."""

    model: str
    project_directory: Path
    policy: ToolPolicy
    prompt: str = ""
    started_at: datetime = field(default_factory=datetime.now)
    status: str = "running"
    tool_calls: list[AgentToolCall] = field(default_factory=list)
    artifacts: set[str] = field(default_factory=set)
    final_answer: str | None = None
    review: str | None = None
    review_error: str | None = None
    error: str | None = None
    duration_seconds: float | None = None

    def summary(self) -> str:
        """Return a short, human-readable report suitable for a UI."""
        lines = [
            "AGENT RUN REPORT",
            f"Model: {self.model}",
            f"Project: {self.project_directory}",
            f"Policy: {self.policy.value}",
            f"Status: {self.status}",
            f"Tools: {len(self.tool_calls)} call(s)",
        ]
        if self.artifacts:
            lines.append("Artifacts: " + ", ".join(sorted(self.artifacts)))
        if self.error:
            lines.append(f"Error: {self.error}")
        if self.review:
            lines.append("Review: completed")
        if self.review_error:
            lines.append(f"Review error: {self.review_error}")
        return "\n".join(lines)


def format_session_info(
    run: AgentRun,
    *,
    schema_profile: str,
    options: dict[str, int | float],
    max_steps: int,
    run_confirm: bool,
    auto_continue: bool,
    review_enabled: bool,
) -> str:
    """Return live, non-sensitive metadata that a model can cite in its final reply."""
    elapsed = max(0.0, (datetime.now() - run.started_at).total_seconds())
    return "\n".join(
        [
            "SESSION INFO",
            f"Model: {run.model}",
            f"Project: {run.project_directory}",
            f"Tool policy: {run.policy.value}",
            f"Schema profile: {schema_profile}",
            f"Options: {json.dumps(options, ensure_ascii=False, sort_keys=True)}",
            f"Run confirmation: {run_confirm}",
            f"Auto continue: {auto_continue}",
            f"Reviewer enabled: {review_enabled}",
            f"Started: {run.started_at.astimezone().isoformat(timespec='seconds')}",
            f"Elapsed: {elapsed:.1f} s",
            f"Tool calls so far: {len(run.tool_calls)} / {max_steps} step limit",
        ]
    )


def database_tool_call(call: AgentToolCall) -> dict[str, object]:
    """Return a compact tool record without the full contents of written files."""
    arguments = dict(call.arguments)
    for field_name in ("content", "stdin", "patch"):
        field_value = arguments.pop(field_name, None)
        if isinstance(field_value, str):
            arguments[f"{field_name}_characters"] = len(field_value)
    return {
        "step": call.step,
        "name": call.name,
        "arguments": arguments,
        "status": call.status,
        "result_summary": call.result.replace("\r\n", "\n")[:1000],
    }


def record_agent_run(
    run: AgentRun,
    *,
    database_path: Path,
    schema_path: Path,
    project_root: Path,
    selector: str,
    instruction: str,
    run_confirm: bool,
    task: str = "cli_agent",
    agent_id: str | None = None,
) -> int:
    """Store one completed run through the shared task-database contract."""
    if run.status != "completed" or run.final_answer is None:
        raise ValueError("Only completed agent runs with a final answer can be recorded.")
    if not isinstance(selector, str) or not selector.strip():
        raise ValueError("Agent-run selector must be non-empty text.")
    if not isinstance(instruction, str):
        raise ValueError("Agent-run instruction must be text.")
    if not isinstance(task, str) or not task.strip():
        raise ValueError("Agent-run task must be non-empty text.")
    from lib.wrapp_db import record_task_output

    try:
        project_label = run.project_directory.resolve().relative_to(project_root.resolve()).as_posix()
    except ValueError as error:
        raise ValueError("Agent-run project must stay inside the project root.") from error
    duration = run.duration_seconds if run.duration_seconds is not None else 0.0
    parameters = {
        "agent_policy": run.policy.value,
        "status": run.status,
        "started_at": run.started_at.astimezone().isoformat(timespec="seconds"),
        "tool_calls": [database_tool_call(call) for call in run.tool_calls],
        "artifacts": sorted(run.artifacts),
        "review": run.review,
        "review_error": run.review_error,
        "run_confirm": run_confirm,
    }
    if agent_id is not None:
        parameters["agent_id"] = agent_id
    return record_task_output(
        database_path,
        schema_path,
        project=project_label,
        selector=selector,
        task=task,
        model=run.model,
        parameters=parameters,
        prompt=run.prompt,
        instruction=instruction,
        answer=run.final_answer,
        key1=f"{duration:.1f}",
    )


@dataclass
class AgentCallbacks:
    """Optional presentation hooks; the engine never writes to the terminal."""

    on_status: Callable[[str], None] | None = None
    on_thinking: Callable[[str], None] | None = None
    on_content: Callable[[str], None] | None = None
    on_tool_call: Callable[[str, dict[str, object]], None] | None = None
    on_tool_result: Callable[[str, str], None] | None = None


def load_tool_schema(path: Path, profile: str = "extended") -> list[dict[str, object]]:
    """Load one named profile from the declarative Ollama tool schema file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"Cannot read tool schema {path}: {error}") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"Tool schema is not valid JSON: {path}: {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"Tool schema must contain a JSON object: {path}")
    tools = data.get("tools")
    profiles = data.get("profiles")
    if not isinstance(tools, dict) or not tools:
        raise ValueError(f"Tool schema requires a non-empty 'tools' object: {path}")
    if not isinstance(profiles, dict):
        raise ValueError(f"Tool schema requires a 'profiles' object: {path}")
    names = profiles.get(profile)
    if not isinstance(names, list) or not names or not all(isinstance(name, str) for name in names):
        raise ValueError(f"Tool schema profile '{profile}' must contain a non-empty name list: {path}")

    selected: list[dict[str, object]] = []
    unknown = [name for name in names if name not in tools]
    if unknown:
        raise ValueError(f"Tool schema profile '{profile}' references unknown tool(s): {', '.join(unknown)}")
    for name in names:
        tool = tools[name]
        if not isinstance(tool, dict) or not isinstance(tool.get("function"), dict):
            raise ValueError(f"Tool schema tool '{name}' must contain a function object.")
        function = tool["function"]
        if function.get("name") != name:
            raise ValueError(f"Tool schema tool '{name}' must have the same function name.")
        selected.append(tool)
    return selected


def schema_tool_names(schema: Iterable[dict[str, object]]) -> set[str]:
    """Extract names from a validated Ollama tool schema."""
    names: set[str] = set()
    for tool in schema:
        function = tool.get("function")
        if not isinstance(function, dict) or not isinstance(function.get("name"), str):
            raise ValueError("Every tool schema function must have a string name.")
        names.add(function["name"])
    return names


def tools_for_schema(schema: Iterable[dict[str, object]], available_tools: dict[str, AgentTool]) -> dict[str, AgentTool]:
    """Select exactly the implementations exposed by one declarative tool schema."""
    names = schema_tool_names(schema)
    missing = sorted(names.difference(available_tools))
    if missing:
        raise ValueError(f"Tool schema references unavailable implementation(s): {', '.join(missing)}")
    return {name: available_tools[name] for name in names}


def _confirm_or_decline(confirm: Confirm, message: str) -> bool:
    try:
        return bool(confirm(message))
    except (EOFError, KeyboardInterrupt):
        return False


def apply_unified_patch(original: str, patch: str) -> str:
    """Apply standard unified-diff hunks, rejecting stale or malformed context."""
    if not isinstance(patch, str) or not patch.strip():
        raise ValueError("Patch must be non-empty text.")
    original_lines = original.splitlines()
    patch_lines = patch.splitlines()
    output: list[str] = []
    source_index = 0
    index = 0
    applied_hunks = 0
    while index < len(patch_lines):
        line = patch_lines[index]
        if line.startswith("--- ") or line.startswith("+++ ") or line == "\\ No newline at end of file":
            index += 1
            continue
        match = UNIFIED_HUNK_RE.match(line)
        if match is None:
            raise ValueError(f"Expected a unified-diff hunk header, got: {line!r}")
        old_start = int(match.group(1))
        old_count = int(match.group(2) or "1")
        new_count = int(match.group(4) or "1")
        hunk_source_index = 0 if old_start == 0 else old_start - 1
        if hunk_source_index < source_index or hunk_source_index > len(original_lines):
            raise ValueError("Patch hunk location is outside the source file or overlaps a previous hunk.")
        output.extend(original_lines[source_index:hunk_source_index])
        source_index = hunk_source_index
        index += 1
        old_seen = 0
        new_seen = 0
        while index < len(patch_lines) and not patch_lines[index].startswith("@@ "):
            body_line = patch_lines[index]
            if body_line == "\\ No newline at end of file":
                index += 1
                continue
            if not body_line or body_line[0] not in {" ", "+", "-"}:
                raise ValueError(f"Invalid unified-diff line: {body_line!r}")
            operation, value = body_line[0], body_line[1:]
            if operation in {" ", "-"}:
                if source_index >= len(original_lines) or original_lines[source_index] != value:
                    raise ValueError("Patch context does not match the current file.")
                source_index += 1
                old_seen += 1
            if operation in {" ", "+"}:
                output.append(value)
                new_seen += 1
            index += 1
        if old_seen != old_count or new_seen != new_count:
            raise ValueError("Patch hunk line counts do not match its header.")
        applied_hunks += 1
    if not applied_hunks:
        raise ValueError("Patch contains no unified-diff hunks.")
    output.extend(original_lines[source_index:])
    rendered = "\n".join(output)
    return rendered + ("\n" if original.endswith("\n") and rendered else "")


def apply_context_patch(original: str, patch: str, expected_path: str) -> str:
    """Apply the common ``*** Begin Patch`` format using unique source context.

    Tool-capable models often produce this compact patch syntax rather than a
    numbered unified diff.  It is accepted only for one declared target file
    and every hunk must identify exactly one existing source fragment.
    """
    if not isinstance(patch, str) or not patch.strip():
        raise ValueError("Patch must be non-empty text.")
    lines = patch.splitlines()
    if len(lines) < 4 or lines[0] != "*** Begin Patch" or lines[-1] != "*** End Patch":
        raise ValueError("Expected a *** Begin Patch ... *** End Patch patch.")
    header = lines[1]
    prefix = "*** Update File: "
    if not header.startswith(prefix):
        raise ValueError("Context patch must declare exactly one '*** Update File:' target.")
    declared_path = header[len(prefix) :].strip().replace("\\", "/")
    allowed_paths = {expected_path.replace("\\", "/"), f"a/{expected_path}", f"b/{expected_path}"}
    if declared_path not in allowed_paths:
        raise ValueError(f"Context patch target {declared_path!r} does not match {expected_path!r}.")
    body = lines[2:-1]
    hunks: list[list[str]] = []
    current_hunk: list[str] | None = None
    for line in body:
        if line == "@@":
            if current_hunk is not None:
                if not current_hunk:
                    raise ValueError("Context patch contains an empty hunk.")
                hunks.append(current_hunk)
            current_hunk = []
            continue
        if current_hunk is None:
            raise ValueError("Context patch needs '@@' before its changed lines.")
        if not line or line[0] not in {" ", "+", "-"}:
            raise ValueError(f"Invalid context-patch line: {line!r}")
        current_hunk.append(line)
    if current_hunk is None or not current_hunk:
        raise ValueError("Context patch contains no changed hunks.")
    hunks.append(current_hunk)

    updated = original
    for hunk in hunks:
        source = "\n".join(line[1:] for line in hunk if line[0] in {" ", "-"})
        replacement = "\n".join(line[1:] for line in hunk if line[0] in {" ", "+"})
        if not source:
            raise ValueError("Context patch needs existing source context; use write_file for a new file.")
        occurrences = updated.count(source)
        if occurrences != 1:
            detail = "does not match" if occurrences == 0 else "is ambiguous"
            raise ValueError(f"Context patch source {detail} in the current file.")
        updated = updated.replace(source, replacement, 1)
    return updated


def build_file_tools(
    scope: ProjectToolScope,
    policy: ToolPolicy = ToolPolicy.CODE,
    *,
    confirm: Confirm | None = None,
    run_confirm: Confirm | None = None,
    on_artifact: Callable[[str], None] | None = None,
    session_info_provider: Callable[[], str] | None = None,
    max_tool_output_characters: int = MAX_PYTHON_REPORT_CHARACTERS,
) -> dict[str, AgentTool]:
    """Create project-scoped implementations for the tools in ``tool_schema.json``."""
    if isinstance(max_tool_output_characters, bool) or not isinstance(max_tool_output_characters, int) or max_tool_output_characters < 1:
        raise ValueError("max_tool_output_characters must be a positive integer")
    ask = confirm or (lambda message: input(f"{message} [y/N] ").strip().lower() == "y")
    ask_run = ask if policy is ToolPolicy.DRAFT else (run_confirm or ask)

    def list_files(path: str = ".") -> str:
        directory = scope.resolve(path)
        if not directory.is_dir():
            raise ValueError(f"Not a directory: {scope.display_path(directory)}")
        entries = [entry.name + ("/" if entry.is_dir() else "") for entry in directory.iterdir()]
        return "\n".join(sorted(entries)) or "(empty directory)"

    def session_info() -> str:
        """Return live session metadata without reading or changing project files."""
        return session_info_provider() if session_info_provider is not None else "Session information is unavailable for this tool call."

    def hardware_list_devices() -> str:
        """Return the public, allowlisted hardware catalog without accessing BLE."""
        return json.dumps(hw_mcp.list_hardware_devices(), ensure_ascii=False, indent=2)

    def hardware_run_action(
        device_id: str, action_id: str, timeout_seconds: float = hw_mcp.DEFAULT_TIMEOUT_SECONDS
    ) -> str:
        """Run one agent-enabled configured hardware action through the shared allowlist."""
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow hardware actions."
        result = asyncio.run(hw_mcp.run_hardware_action(device_id, action_id, timeout_seconds))
        return json.dumps(result, ensure_ascii=False, indent=2)

    def nostr_status() -> str:
        return json.dumps(nostr_mcp.nostr_status(), ensure_ascii=False, indent=2)

    def nostr_doctor() -> str:
        return json.dumps(nostr_mcp.nostr_doctor(), ensure_ascii=False, indent=2)

    def nostr_list_relays(probe: bool = False) -> str:
        return json.dumps(nostr_mcp.nostr_list_relays(probe), ensure_ascii=False, indent=2)

    def nostr_list_friends() -> str:
        return json.dumps(nostr_mcp.nostr_list_friends(), ensure_ascii=False, indent=2)

    def nostr_list_messages(limit: int | None = None, pending_only: bool = True) -> str:
        return json.dumps(nostr_mcp.nostr_list_messages(limit, pending_only), ensure_ascii=False, indent=2)

    def nostr_get_message(message_id: int) -> str:
        return json.dumps(nostr_mcp.nostr_get_message(message_id), ensure_ascii=False, indent=2)

    def nostr_sync(timeout_seconds: float = 30.0) -> str:
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow Nostr synchronization."
        return json.dumps(nostr_mcp.nostr_sync(timeout_seconds), ensure_ascii=False, indent=2)

    def nostr_mark_handled(message_id: int, report: str) -> str:
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow recording Nostr handling."
        return json.dumps(nostr_mcp.nostr_mark_handled(message_id, report), ensure_ascii=False, indent=2)

    def nostr_reply(message_id: int, text: str) -> str:
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow sending a Nostr reply."
        return json.dumps(nostr_mcp.nostr_reply(message_id, text), ensure_ascii=False, indent=2)

    def nostr_send_friend(friend_name: str, text: str) -> str:
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow sending a Nostr message."
        return json.dumps(nostr_mcp.nostr_send_friend(friend_name, text), ensure_ascii=False, indent=2)

    def system_datetime() -> str:
        """Return the local system time without reading project files."""

        return json.dumps({"datetime": wrapp_services.system_datetime()}, ensure_ascii=False)

    def system_wait(seconds: int) -> str:
        """Wait a small, explicit amount of time without performing another action."""
        if isinstance(seconds, bool) or not isinstance(seconds, int) or not 1 <= seconds <= 60:
            raise ValueError("Tool argument 'seconds' must be a whole number from 1 through 60.")
        time.sleep(seconds)
        return json.dumps({"ok": True, "waited_seconds": seconds}, ensure_ascii=False)

    def network_ping() -> str:
        """Ping the fixed diagnostic target once without modifying project files."""

        result = wrapp_services.network_ping()
        public_result = {key: value for key, value in result.items() if key != "output"}
        return json.dumps(public_result, ensure_ascii=False)

    def read_file(path: str, start_line: int | None = None, end_line: int | None = None) -> str:
        """Read a complete UTF-8 file or an inclusive, one-based line range."""
        file_path = scope.resolve(path)
        if not file_path.is_file():
            raise ValueError(f"Not a file: {scope.display_path(file_path)}")
        if scope.is_sensitive_file(file_path):
            raise ValueError("Reading local secret files such as .env is unavailable to the agent.")
        if start_line is not None and (isinstance(start_line, bool) or not isinstance(start_line, int) or start_line < 1):
            raise ValueError("Tool argument 'start_line' must be a positive whole number.")
        if end_line is not None and (isinstance(end_line, bool) or not isinstance(end_line, int) or end_line < 1):
            raise ValueError("Tool argument 'end_line' must be a positive whole number.")
        if start_line is not None and end_line is not None and end_line < start_line:
            raise ValueError("'end_line' must not be before 'start_line'.")
        content = file_path.read_text(encoding="utf-8")
        if start_line is None and end_line is None:
            return content
        lines = content.splitlines(keepends=True)
        first = (start_line or 1) - 1
        last = end_line if end_line is not None else len(lines)
        if first >= len(lines):
            raise ValueError(f"Start line {first + 1} is beyond the end of {scope.display_path(file_path)}.")
        return "".join(lines[first:last])

    def find_text(
        query: str,
        path: str = ".",
        glob: str = "*",
        case_sensitive: bool = False,
        max_results: int = 50,
    ) -> str:
        """Search bounded project text files and return matching file-and-line locations."""
        if not isinstance(query, str) or not query:
            raise ValueError("Tool argument 'query' must be non-empty text.")
        if not isinstance(glob, str) or not glob or Path(glob).is_absolute() or ".." in Path(glob).parts:
            raise ValueError("Tool argument 'glob' must be a relative file pattern.")
        if not isinstance(case_sensitive, bool):
            raise ValueError("Tool argument 'case_sensitive' must be true or false.")
        if isinstance(max_results, bool) or not isinstance(max_results, int) or not 1 <= max_results <= 200:
            raise ValueError("Tool argument 'max_results' must be a whole number from 1 through 200.")
        search_path = scope.resolve(path)
        if not search_path.exists():
            raise ValueError(f"Search path does not exist: {scope.display_path(search_path)}")
        if not search_path.is_dir() and not search_path.is_file():
            raise ValueError(f"Search path is not a file or directory: {scope.display_path(search_path)}")
        if search_path.is_file() and scope.is_sensitive_file(search_path):
            raise ValueError("Searching local secret files such as .env is unavailable to the agent.")

        def file_paths() -> Iterable[Path]:
            if search_path.is_file():
                yield search_path
                return
            scanned = 0
            for directory_name, directory_names, filenames in os.walk(search_path, followlinks=False):
                directory_names[:] = [name for name in directory_names if name not in SEARCH_EXCLUDED_DIRECTORIES]
                for filename in filenames:
                    scanned += 1
                    if scanned > MAX_SEARCHED_FILES:
                        return
                    candidate = Path(directory_name, filename)
                    if scope.is_sensitive_file(candidate):
                        continue
                    try:
                        resolved = candidate.resolve()
                        resolved.relative_to(scope.root)
                        relative = resolved.relative_to(search_path)
                    except ValueError:
                        continue
                    if fnmatch.fnmatch(relative.as_posix(), glob) or fnmatch.fnmatch(resolved.name, glob):
                        yield resolved

        needle = query if case_sensitive else query.casefold()
        matches: list[str] = []
        skipped_large = 0
        for file_path in file_paths():
            try:
                if file_path.stat().st_size > MAX_SEARCH_FILE_BYTES:
                    skipped_large += 1
                    continue
                content = file_path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            for line_number, line in enumerate(content.splitlines(), start=1):
                haystack = line if case_sensitive else line.casefold()
                if needle in haystack:
                    preview = line.strip()
                    if len(preview) > 300:
                        preview = preview[:297] + "..."
                    matches.append(f"{scope.display_path(file_path)}:{line_number}: {preview}")
                    if len(matches) >= max_results:
                        summary = f"{len(matches)} result(s); limit reached"
                        if skipped_large:
                            summary += f"; skipped {skipped_large} large file(s)"
                        return summary + "\n" + "\n".join(matches)
        if not matches:
            return "(no matches)"
        summary = f"{len(matches)} result(s)"
        if skipped_large:
            summary += f"; skipped {skipped_large} large file(s)"
        return summary + "\n" + "\n".join(matches)

    def file_info(path: str) -> str:
        """Return non-content metadata for one scoped file or directory."""
        target = scope.resolve(path)
        if not target.exists():
            raise ValueError(f"Path does not exist: {scope.display_path(target)}")
        stat = target.stat()
        kind = "directory" if target.is_dir() else "file" if target.is_file() else "other"
        lines = [
            f"Path: {scope.display_path(target)}",
            f"Type: {kind}",
            f"Size: {stat.st_size} bytes",
            f"Modified: {datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(timespec='seconds')}",
        ]
        if target.is_file():
            lines.append(f"Extension: {target.suffix.casefold() or '(none)'}")
        elif target.is_dir():
            try:
                lines.append(f"Direct entries: {sum(1 for _ in target.iterdir())}")
            except OSError:
                lines.append("Direct entries: unavailable")
        return "\n".join(lines)

    def write_file(path: str, content: str) -> str:
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow writing files."
        file_path = scope.resolve(path)
        relative_path = scope.display_path(file_path)
        if policy is ToolPolicy.DRAFT and not _confirm_or_decline(ask, f"Write '{relative_path}'?"):
            return "The user declined to write this file."
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        if on_artifact is not None:
            on_artifact(relative_path)
        return f"Saved {relative_path} ({len(content)} characters)"

    def replace_text(path: str, old_text: str, new_text: str) -> str:
        """Replace exactly one literal fragment, using normal write policy and reporting."""
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow modifying files."
        if not isinstance(old_text, str) or not old_text:
            raise ValueError("old_text must be non-empty text.")
        if not isinstance(new_text, str):
            raise ValueError("new_text must be text.")
        original = scope.resolve(path).read_text(encoding="utf-8")
        if original.count(old_text) != 1:
            raise ValueError("old_text must occur exactly once; read the file and include unique context.")
        return write_file(path, original.replace(old_text, new_text, 1))

    def apply_patch(path: str | None = None, patch: str = "") -> str:
        """Apply one file patch, optionally taking its path from a context header."""
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow modifying files."
        if not isinstance(patch, str) or not patch.strip():
            raise ValueError("patch must be non-empty text.")
        lines = patch.strip().splitlines()
        add_file = False
        if lines[0] == "*** Begin Patch":
            headers = [line for line in lines if line.startswith(("*** Add File:", "*** Update File:", "*** Delete File:", "*** Move to:"))]
            if (len(headers) != 1 or len(lines) < 3 or headers[0] != lines[1]
                    or lines[-1] != "*** End Patch"
                    or not headers[0].startswith(("*** Add File: ", "*** Update File: "))):
                raise ValueError("Provide exactly one Add File or Update File patch; delete/move and multiple files are unsupported.")
            header_path = headers[0].split(": ", 1)[1].strip()
            if not header_path:
                raise ValueError("Patch header must contain a project-relative file path.")
            if path is not None and scope.resolve(path) != scope.resolve(header_path):
                raise ValueError("Patch header path does not match the path argument.")
            path = header_path
            add_file = headers[0].startswith("*** Add File: ")
        if not isinstance(path, str) or not path.strip():
            raise ValueError("Provide path for unified diffs, or a single *** Add File: PATH / *** Update File: PATH header.")
        file_path = scope.resolve(path)
        if add_file:
            if file_path.exists():
                raise ValueError("Add File target already exists; use Update File to edit it.")
            if any(not line.startswith("+") for line in lines[2:-1]):
                raise ValueError("Every Add File content line must start with '+'.")
            content = "\n".join(line[1:] for line in lines[2:-1])
            if lines[2:-1]:
                content += "\n"
            return write_file(path, content)
        if not file_path.is_file():
            raise ValueError(f"Not a file: {scope.display_path(file_path)}. Use write_file(path, content) or an Add File patch for a new file.")
        relative_path = scope.display_path(file_path)
        if policy is ToolPolicy.DRAFT and not _confirm_or_decline(ask, f"Apply patch to '{relative_path}'?"):
            return "The user declined to apply this patch."
        original = file_path.read_text(encoding="utf-8")
        updated = (
            apply_context_patch(original, patch, relative_path)
            if isinstance(patch, str) and patch.lstrip().startswith("*** Begin Patch")
            else apply_unified_patch(original, patch)
        )
        if updated == original:
            return f"No changes applied to {relative_path}."
        file_path.write_text(updated, encoding="utf-8")
        if on_artifact is not None:
            on_artifact(relative_path)
        return f"Patched {relative_path} ({len(updated)} characters)"

    def run_command(command: str, stdin: str | None = None) -> str:
        """Run a project-local shell command, optionally supplying text on stdin."""
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow running commands."
        if stdin is not None and not isinstance(stdin, str):
            raise ValueError("Tool argument 'stdin' must be text or null.")
        suffix = " with supplied stdin" if stdin is not None else ""
        if not _confirm_or_decline(ask_run, f"Run '{command}'{suffix}?"):
            return "The user declined to run this command."
        result = subprocess.run(
            command,
            shell=True,
            cwd=scope.root,
            capture_output=True,
            text=True,
            input=stdin,
            timeout=120,
        )
        output = (result.stdout + result.stderr).strip()
        status = f"(exit code {result.returncode})"
        return f"{output}\n{status}" if output else status

    def toolchain_info() -> str:
        """Report compiler commands visible in PATH without running or modifying them."""
        candidates = {
            "C": ("cc", "gcc", "clang", "cl"),
            "C++": ("c++", "g++", "clang++", "cl"),
            "Rust": ("rustc", "cargo"),
        }
        lines = [f"System: {platform.system()} {platform.release()}"]
        for language, commands in candidates.items():
            available = [f"{command}: {path}" for command in commands if (path := shutil.which(command))]
            lines.append(f"{language}: " + ("; ".join(available) if available else "not found in PATH"))
        lines.append("Note: Microsoft cl.exe may require a Visual Studio Developer Command Prompt.")
        return "\n".join(lines)

    def project_python() -> tuple[Path, str]:
        """Return the project virtual-environment interpreter, or this Python."""
        interpreter_location = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
        for environment_name in (".venv", "venv"):
            candidate = scope.root / environment_name / interpreter_location[0] / interpreter_location[1]
            if candidate.is_file():
                return candidate, environment_name
        return Path(sys.executable), "current Python"

    def python_runtime_info() -> str:
        """Report the selected interpreter and pygame metadata without installing anything."""
        interpreter, source = project_python()
        probe = (
            "from importlib.metadata import PackageNotFoundError, version; "
            "\ntry: print(version('pygame'))\nexcept PackageNotFoundError: print('not installed')"
        )
        try:
            result = subprocess.run(
                [str(interpreter), "-c", probe],
                cwd=scope.root,
                capture_output=True,
                text=True,
                timeout=10,
            )
            pygame_status = result.stdout.strip() if result.returncode == 0 else "could not query"
        except OSError as error:
            pygame_status = f"could not query ({error})"
        lines = [
            f"Interpreter: {interpreter}",
            f"Source: {source}",
            f"Python: {sys.version.split()[0] if source == 'current Python' else 'project environment'}",
            f"pygame: {pygame_status or 'not installed'}",
            "Virtual environments and packages are managed manually in this version.",
        ]
        return "\n".join(lines)

    def run_python(
        path: str,
        args: list[str] | None = None,
        stdin: str | None = None,
        timeout_seconds: int = DEFAULT_PYTHON_TIMEOUT_SECONDS,
    ) -> str:
        """Run one scoped Python file through the selected project interpreter."""
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow running programs."
        file_path = scope.resolve(path)
        if file_path.suffix.casefold() != ".py" or not file_path.is_file():
            raise ValueError(f"Python source file not found: {scope.display_path(file_path)}")
        if args is not None and (not isinstance(args, list) or not all(isinstance(value, str) for value in args)):
            raise ValueError("Tool argument 'args' must be an array of text values.")
        if stdin is not None and not isinstance(stdin, str):
            raise ValueError("Tool argument 'stdin' must be text or null.")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= MAX_PYTHON_TIMEOUT_SECONDS:
            raise ValueError(f"Tool argument 'timeout_seconds' must be a whole number from 1 through {MAX_PYTHON_TIMEOUT_SECONDS}.")
        interpreter, source = project_python()
        relative_path = scope.display_path(file_path)
        suffix = " with supplied stdin" if stdin is not None else ""
        if not _confirm_or_decline(ask_run, f"Run Python '{relative_path}' using {source}{suffix}?"):
            return "The user declined to run this Python program."
        command = [str(interpreter), relative_path, *(args or [])]
        try:
            result = subprocess.run(
                command,
                cwd=scope.root,
                capture_output=True,
                text=True,
                input=stdin,
                timeout=timeout_seconds,
            )
            outcome = "completed" if result.returncode == 0 else "failed"
            exit_code = str(result.returncode)
            stdout, stderr = result.stdout, result.stderr
        except subprocess.TimeoutExpired as error:
            outcome = "timed out"
            exit_code = "unavailable"
            stdout = error.stdout or ""
            stderr = error.stderr or ""
        output = (str(stdout) + str(stderr)).strip()
        if len(output) > max_tool_output_characters:
            output = output[:max_tool_output_characters] + "\n[Python output truncated.]"
        lines = [
            "PYTHON RUN REPORT",
            f"Path: {relative_path}",
            f"Interpreter: {interpreter}",
            f"Source: {source}",
            f"Timeout: {timeout_seconds} s",
            f"Outcome: {outcome}",
            f"Exit code: {exit_code}",
        ]
        if output:
            lines.extend(["Output:", output])
        return "\n".join(lines)

    def run_pygame(path: str, frame: int = 60, timeout_seconds: int = 30,
                   args: list[str] | None = None) -> str:
        """Capture a bounded headless run using the project interpreter."""
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow running programs."
        source_path = scope.resolve(path)
        output_path = scope.resolve("pygame.png")
        if source_path.suffix.lower() != ".py" or not source_path.is_file():
            raise ValueError(
                "run_pygame.path is the INPUT Python script, not the output image. "
                'Example: run_pygame({"path":"platformer.py"}). '
                "pygame.png is saved automatically. args contains only optional script flags/values, "
                "not the script filename. Use the actual existing .py path in this project."
            )
        for name, value, limit in (("frame", frame, 3600), ("timeout_seconds", timeout_seconds, 120)):
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= limit:
                raise ValueError(f"{name} must be an integer from 1 through {limit}.")
        if args is not None and (not isinstance(args, list) or not all(isinstance(arg, str) for arg in args)):
            raise ValueError("args must be an array of strings.")
        interpreter, source = project_python()
        if not _confirm_or_decline(ask_run, f"Run Pygame '{path}' using {source} and save pygame.png?"):
            return "The user declined the Pygame capture."
        helper = Path(__file__).with_name("pygame_capture.py")
        environment = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
                           PYGAME_HIDE_SUPPORT_PROMPT="1")
        with tempfile.TemporaryDirectory(prefix="pygame-capture-") as temporary_directory:
            captured = Path(temporary_directory) / "capture.png"
            command = [str(interpreter), str(helper), str(source_path), str(captured), str(frame), *(args or [])]
            try:
                result = subprocess.run(command, cwd=scope.root, env=environment, capture_output=True,
                                        text=True, input="", timeout=timeout_seconds)
            except subprocess.TimeoutExpired:
                return "PYGAME CAPTURE REPORT\nOutcome: timed out\nExit code: unavailable\nNo new screenshot saved; any existing pygame.png is from an earlier run."
            output = (result.stdout + result.stderr).strip()[:max_tool_output_characters]
            success = result.returncode == 0 and captured.is_file()
            if success:
                shutil.copyfile(captured, output_path)
                if on_artifact is not None:
                    on_artifact("pygame.png")
            status = ("Screenshot: pygame.png\nStopped after the requested display update. "
                      "This is a visual sample, not a gameplay or collision test. Use inspect_image next.") if success else (
                      "No new screenshot saved; any existing pygame.png is from an earlier run.")
            return f"PYGAME CAPTURE REPORT\nOutcome: {'captured' if success else 'failed'}\nExit code: {result.returncode}\n{status}\n{output}"

    def inspect_image(path: str, question: str = "Describe the entire screenshot in detail: windows, panels, controls, all readable text, objects, their positions and visible problems.") -> ImageInspection:
        """Load a bounded project PNG/JPEG for a separate vision inference."""
        image_path = scope.resolve(path)
        if scope.is_sensitive_file(image_path) or not image_path.is_file():
            raise ValueError("Image must be an existing non-secret project file.")
        if not isinstance(question, str) or not question.strip() or len(question) > 4000:
            raise ValueError("question must contain 1 through 4000 characters.")
        if image_path.stat().st_size > 8 * 1024 * 1024:
            raise ValueError("Image exceeds the 8 MiB limit.")
        data = image_path.read_bytes()
        if not (data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff")):
            raise ValueError("Only PNG and JPEG images are supported.")
        return ImageInspection(scope.display_path(image_path), base64.b64encode(data).decode("ascii"), question)

    def web_runtime_info() -> str:
        """Report Node.js and PATH-visible browsers without launching them."""
        node_path = shutil.which("node")
        browsers = _web_browser_paths()
        lines = [f"Node.js: {node_path or 'not found in PATH'}"]
        if browsers:
            lines.append("Browsers: " + "; ".join(f"{name}: {path}" for name, path in browsers.items()))
        else:
            lines.append("Browsers: not found in PATH")
        lines.append("browser_test and browser_screenshot support Edge, Chrome, or Chromium; browser_open uses the default browser.")
        return "\n".join(lines)

    def serve_project(path: str = ".", port: int = 0) -> str:
        """Serve a scoped directory on a daemonized local HTTP server."""
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow starting a local server."
        if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
            raise ValueError("Tool argument 'port' must be a whole number from 0 through 65535.")
        directory = scope.resolve(path)
        if not directory.is_dir():
            raise ValueError(f"Not a directory: {scope.display_path(directory)}")
        relative_path = scope.display_path(directory)
        if not _confirm_or_decline(ask_run, f"Serve '{relative_path}' on localhost?"):
            return "The user declined to start a local server."
        server = _start_web_server(directory, port)
        return f"Serving {relative_path} at {server.url} (ends with the agent host process)"

    def validate_browser_url(url: str) -> None:
        if not isinstance(url, str) or not url:
            raise ValueError("Tool argument 'url' must be non-empty text.")
        server = _registered_local_server(url)
        if not server.directory.is_relative_to(scope.root):
            raise ValueError("Browser URL must belong to the active project.")
        if urlparse(url).username is not None or urlparse(url).password is not None:
            raise ValueError("Browser URL must not contain credentials.")

    def browser_open(url: str) -> str:
        """Hand a project URL to the user's browser without closing it afterward."""
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow opening a browser."
        validate_browser_url(url)
        if not _confirm_or_decline(ask_run, f"Open {url} in your browser and leave it open?"):
            return "The user declined to open the browser."
        try:
            opened = webbrowser.open(url, new=2)
        except (OSError, webbrowser.Error) as error:
            return f"Browser could not be opened: {error}"
        if not opened:
            return "Browser launch was not accepted; open the URL manually: " + url
        return f"Browser launch requested: {url}\nThe tab is left open. The local server ends when the agent host process exits. This does not verify rendering."

    def browser_screenshot(url: str, width: int = 1280, height: int = 720) -> str:
        """Capture a fresh viewport PNG without replacing an artifact on failure."""
        if policy is ToolPolicy.OBSERVE:
            return "The current observe policy does not allow saving browser screenshots."
        validate_browser_url(url)
        for name, value in (("width", width), ("height", height)):
            if isinstance(value, bool) or not isinstance(value, int) or not 240 <= value <= 4096:
                raise ValueError(f"{name} must be an integer from 240 through 4096.")
        output_path = scope.resolve("browser.png")
        browsers = _web_browser_paths()
        executable = next((browsers[name] for name in WEB_BROWSER_COMMANDS if name != "firefox" and name in browsers), None)
        stale = "No new screenshot saved; any existing browser.png is from an earlier run."
        if executable is None:
            return "No supported Chromium-family browser found. " + stale
        if not _confirm_or_decline(ask_run, f"Capture {url} and save browser.png?"):
            return "The user declined the browser capture. " + stale
        try:
            with tempfile.TemporaryDirectory(prefix="agent-browser-") as temporary_directory:
                captured = Path(temporary_directory) / "capture.png"
                result = subprocess.run(
                    [executable, "--headless", "--disable-gpu", "--no-first-run",
                     "--no-default-browser-check", "--disable-background-networking",
                     "--host-resolver-rules=MAP * 0.0.0.0,EXCLUDE localhost,EXCLUDE 127.0.0.1",
                     f"--user-data-dir={Path(temporary_directory) / 'profile'}",
                     f"--window-size={width},{height}", "--force-device-scale-factor=1",
                     "--timeout=10000", f"--screenshot={captured}", url],
                    capture_output=True, text=True, timeout=30,
                )
                if result.returncode or not captured.is_file() or not captured.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"):
                    return f"Browser capture failed (exit code {result.returncode}). {stale}\n{result.stderr[:1000]}"
                shutil.copyfile(captured, output_path)
        except (OSError, subprocess.TimeoutExpired) as error:
            return f"Browser capture could not run: {error}\n{stale}"
        if on_artifact is not None:
            on_artifact("browser.png")
        return "Screenshot saved: browser.png\nUse inspect_image to inspect it. This viewport sample does not verify interactions or the entire page."

    def browser_test(url: str, expected_text: str | None = None) -> str:
        """Inspect local rendered DOM text using a temporary headless Chromium profile."""
        if not isinstance(url, str) or not url:
            raise ValueError("Tool argument 'url' must be non-empty text.")
        if expected_text is not None and (not isinstance(expected_text, str) or not expected_text):
            raise ValueError("Tool argument 'expected_text' must be non-empty text or null.")
        validate_browser_url(url)
        browsers = _web_browser_paths()
        executable = next((browsers[name] for name in ("msedge", "google-chrome", "chrome", "chromium", "chromium-browser") if name in browsers), None)
        if executable is None:
            return "No supported Chromium-family browser was found in PATH; browser_test was not run."
        if policy is ToolPolicy.DRAFT and not _confirm_or_decline(ask_run, f"Test {url} in Chromium?"):
            return "The user declined to run the browser test."
        try:
            with tempfile.TemporaryDirectory(prefix="agent-browser-") as profile_directory:
                result = subprocess.run(
                    [
                        executable,
                        "--headless",
                        "--disable-gpu",
                        "--no-first-run",
                        "--no-default-browser-check",
                        "--disable-background-networking",
                        "--host-resolver-rules=MAP * 0.0.0.0,EXCLUDE localhost,EXCLUDE 127.0.0.1",
                        f"--user-data-dir={profile_directory}",
                        "--dump-dom",
                        url,
                    ],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
        except (OSError, subprocess.TimeoutExpired) as error:
            return f"browser_test could not run: {error}"
        dom = result.stdout.strip()
        if result.returncode:
            detail = (result.stderr or dom).strip()
            return f"browser_test failed (exit code {result.returncode}): {detail[:1000]}"
        if expected_text is not None:
            if expected_text not in dom:
                return f"Rendered DOM did not contain expected text: {expected_text!r}"
            outcome = f"Rendered DOM contains expected text: {expected_text!r}"
        else:
            outcome = "Rendered DOM loaded successfully."
        preview = dom[:1500] + ("..." if len(dom) > 1500 else "")
        return f"{outcome}\nDOM characters: {len(dom)}\nDOM preview:\n{preview}"

    return {
        "session_info": AgentTool("session_info", session_info, "read"),
        "hardware_list_devices": AgentTool("hardware_list_devices", hardware_list_devices, "read"),
        "hardware_run_action": AgentTool("hardware_run_action", hardware_run_action, "hardware"),
        "nostr_status": AgentTool("nostr_status", nostr_status, "read"),
        "nostr_doctor": AgentTool("nostr_doctor", nostr_doctor, "read"),
        "nostr_list_relays": AgentTool("nostr_list_relays", nostr_list_relays, "read"),
        "nostr_list_friends": AgentTool("nostr_list_friends", nostr_list_friends, "read"),
        "nostr_list_messages": AgentTool("nostr_list_messages", nostr_list_messages, "read"),
        "nostr_get_message": AgentTool("nostr_get_message", nostr_get_message, "read"),
        "nostr_sync": AgentTool("nostr_sync", nostr_sync, "network"),
        "nostr_mark_handled": AgentTool("nostr_mark_handled", nostr_mark_handled, "write"),
        "nostr_reply": AgentTool("nostr_reply", nostr_reply, "network"),
        "nostr_send_friend": AgentTool("nostr_send_friend", nostr_send_friend, "network"),
        "system_datetime": AgentTool("system_datetime", system_datetime, "read"),
        "system_wait": AgentTool("system_wait", system_wait, "read"),
        "network_ping": AgentTool("network_ping", network_ping, "network"),
        "list_files": AgentTool("list_files", list_files, "read"),
        "read_file": AgentTool("read_file", read_file, "read"),
        "find_text": AgentTool("find_text", find_text, "read"),
        "file_info": AgentTool("file_info", file_info, "read"),
        "write_file": AgentTool("write_file", write_file, "write"),
        "replace_text": AgentTool("replace_text", replace_text, "write"),
        "apply_patch": AgentTool("apply_patch", apply_patch, "write"),
        "toolchain_info": AgentTool("toolchain_info", toolchain_info, "read"),
        "python_runtime_info": AgentTool("python_runtime_info", python_runtime_info, "read"),
        "run_python": AgentTool("run_python", run_python, "command"),
        "run_pygame": AgentTool("run_pygame", run_pygame, "command"),
        "inspect_image": AgentTool("inspect_image", inspect_image, "read"),
        "web_runtime_info": AgentTool("web_runtime_info", web_runtime_info, "read"),
        "serve_project": AgentTool("serve_project", serve_project, "command"),
        "browser_test": AgentTool("browser_test", browser_test, "read"),
        "browser_screenshot": AgentTool("browser_screenshot", browser_screenshot, "command"),
        "browser_open": AgentTool("browser_open", browser_open, "command"),
        "run_command": AgentTool("run_command", run_command, "command"),
    }


class AgentEngine:
    """Run native Ollama chat/tool conversations without a CLI dependency."""

    def __init__(
        self,
        *,
        api: ollama_api,
        model: str,
        tool_schema: list[dict[str, object]],
        tools: dict[str, AgentTool],
        max_steps: int = DEFAULT_MAX_STEPS,
        vision_model: str | None = None,
        timeout_seconds: float,
        options: dict[str, int | float] | None = None,
        think: bool | str | None = None,
        auto_continue: bool = False,
        verbose: bool = False,
        callbacks: AgentCallbacks | None = None,
        log_enabled: bool = False,
        log_label: str = "agent",
        post: Callable[..., requests.Response] = requests.post,
    ) -> None:
        if max_steps <= 0:
            raise ValueError("max_steps must be greater than zero")
        schema_names = schema_tool_names(tool_schema)
        if schema_names != set(tools):
            raise ValueError(
                "Tool schema and implementations differ: "
                f"schema={sorted(schema_names)}, implementation={sorted(tools)}"
            )
        self.api = api
        self.model = model
        self.tool_schema = tool_schema
        self.tools = tools
        self.max_steps = max_steps
        self.vision_model = vision_model
        self.timeout_seconds = timeout_seconds
        self.options = dict(api.default_options if options is None else options)
        if think is not None and not isinstance(think, bool) and not (isinstance(think, str) and think in THINKING_LEVELS):
            raise ValueError("think must be true, false, 'low', 'medium', or 'high' when present")
        self.think = False if think is None else think
        self.auto_continue = auto_continue
        self.verbose = verbose
        self.callbacks = callbacks or AgentCallbacks()
        self._post = post
        self.log_enabled = log_enabled
        self.log_label = log_label
        self._log_directory: Path | None = None
        self._last_log_model: dict[str, object] | None = None
        self._log_step = 0

    def _log(self, event: str, **details: object) -> None:
        if self.log_enabled and self._log_directory is not None:
            log_event(self._log_directory, self.log_label,
                      {"step": self._log_step, "event": event, **details}, compact=True)

    def _log_model(self, **settings: object) -> None:
        if settings != self._last_log_model:
            self._log("model", **settings)
            self._last_log_model = dict(settings)

    @staticmethod
    def _token_metrics(response: dict[str, object]) -> dict[str, object]:
        """Use Ollama's measured token counts and nanosecond generation duration."""
        def count(name: str) -> int | None:
            value = response.get(name)
            return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None
        timings = {}
        for field, label in (("load_duration", "load_seconds"), ("prompt_eval_duration", "prompt_eval_seconds")):
            ns = count(field)
            if ns is not None:
                timings[label] = round(ns / 1_000_000_000, 4)
        generated = count("eval_count")
        duration = count("eval_duration")
        return {
            "input_tokens": count("prompt_eval_count") if count("prompt_eval_count") is not None else "unavailable",
            "output_tokens": generated if generated is not None else "unavailable",
            **timings,
            "generation_tokens/sec": round(generated * 1_000_000_000 / duration, 2)
                if generated is not None and duration else "unavailable",
        }

    def _status(self, text: str) -> None:
        if self.callbacks.on_status is not None:
            self.callbacks.on_status(text)

    def _post_chat(self, payload: dict[str, object]) -> requests.Response:
        """Send one chat request using the engine's configured transport."""
        self._log_model(model=payload.get("model"), options=payload.get("options"),
                  think=payload.get("think", "model default"), stream=payload.get("stream"),
                  timeout_seconds=self.timeout_seconds)
        return self._post(
            f"{self.api.base_url}/api/chat",
            json=payload,
            stream=self.verbose,
            timeout=(min(10, self.timeout_seconds), self.timeout_seconds),
        )

    def _call_ollama(self, messages: list[dict[str, object]]) -> dict[str, object]:
        payload: dict[str, object] = {
            "model": self.model,
            "messages": messages,
            "tools": self.tool_schema,
            "stream": self.verbose,
            "options": self.options,
        }
        payload["think"] = self.think
        self._status(f"Waiting for Ollama response (timeout {self.timeout_seconds:g} s)...")
        response = self._post_chat(payload)
        # Thinking levels are model- and Ollama-version-dependent.  A profile
        # must not make a usable agent fail merely because its server rejects
        # that optional API field, so retry once with the model default.
        if self._thinking_setting_rejected(response):
            self._status("Ollama rejected the configured thinking setting; retrying once without it.")
            payload.pop("think", None)
            response = self._post_chat(payload)
        if response.status_code == 404:
            if ollama_api._missing_model_message(response):
                raise RuntimeError(
                    f"Ollama model {self.model!r} is not available. "
                    f"Run 'ollama pull {self.model}' or select an installed model."
                )
            raise RuntimeError("Ollama does not expose /api/chat. Update Ollama and use a tool-capable model.")
        try:
            response.raise_for_status()
        except requests.HTTPError as error:
            try:
                body = response.json()
                detail = body.get("error") if isinstance(body, dict) else None
            except ValueError:
                detail = None
            if isinstance(detail, str) and detail.strip():
                raise requests.HTTPError(
                    f"Ollama model {self.model} (HTTP {response.status_code}): {detail[:2000]}",
                    response=response,
                ) from error
            raise
        if self.verbose:
            return self._collect_streamed_response(response)
        data = response.json()
        if not isinstance(data, dict):
            raise RuntimeError("Ollama chat response must be a JSON object.")
        return data

    @staticmethod
    def _thinking_setting_rejected(response: requests.Response) -> bool:
        """Retry only errors explicitly identifying the thinking setting."""
        if response.status_code not in {400, 422}:
            return False
        try:
            data = response.json()
        except ValueError:
            return False
        if not isinstance(data, dict):
            return False
        detail = data.get("detail")
        if isinstance(detail, list):
            return bool(detail) and all(
                isinstance(item, dict)
                and isinstance(item.get("loc"), list)
                and item["loc"][-1:] == ["think"]
                for item in detail
            )
        message = data.get("error", detail)
        if not isinstance(message, str):
            return False
        return bool(re.search(
            r"(?:\b(?:invalid|unsupported|unknown|unrecognized)\s+(?:(?:value|field|parameter|option)\s+(?:for\s+)?)?[\"']?think(?:ing)?\b"
            r"|\b(?:does not|doesn't|cannot)\s+support\s+think(?:ing)?\b"
            r"|\bthink(?:ing)?[\"']?\s+(?:(?:value|level|field|parameter|option)\s+)?(?:is\s+)?(?:not supported|unsupported|invalid|must be|must have|must only|requires)\b"
            r"|\bcannot unmarshal\b[^\n]*\b(?:\.think|think)\b)",
            message, re.IGNORECASE,
        ))

    def _collect_streamed_response(self, response: requests.Response) -> dict[str, object]:
        thinking_parts: list[str] = []
        content_parts: list[str] = []
        tool_calls: list[object] = []
        metrics: dict[str, object] = {}
        for raw_line in response.iter_lines(decode_unicode=True):
            if not raw_line:
                continue
            try:
                chunk = json.loads(raw_line)
            except json.JSONDecodeError as error:
                raise RuntimeError(f"Ollama returned an invalid streaming JSON chunk: {error}") from error
            if not isinstance(chunk, dict):
                raise RuntimeError("Ollama returned an invalid streaming response chunk.")
            if chunk.get("error"):
                raise RuntimeError(f"Ollama model {self.model}: {str(chunk['error'])[:2000]}")
            for key in ("prompt_eval_count", "eval_count", "eval_duration", "load_duration", "prompt_eval_duration"):
                if key in chunk:
                    metrics[key] = chunk[key]
            message = chunk.get("message")
            if not isinstance(message, dict):
                continue
            thinking = message.get("thinking")
            if isinstance(thinking, str) and thinking:
                thinking_parts.append(thinking)
                if self.callbacks.on_thinking is not None:
                    self.callbacks.on_thinking(thinking)
            content = message.get("content")
            if isinstance(content, str) and content:
                content_parts.append(content)
                if self.callbacks.on_content is not None:
                    self.callbacks.on_content(content)
            chunk_tool_calls = message.get("tool_calls")
            if isinstance(chunk_tool_calls, list):
                tool_calls.extend(chunk_tool_calls)
        message: dict[str, object] = {"role": "assistant", "content": "".join(content_parts)}
        if thinking_parts:
            message["thinking"] = "".join(thinking_parts)
        if tool_calls:
            message["tool_calls"] = tool_calls
        return {"message": message, **metrics}

    def _inspect_image(self, image: ImageInspection) -> str:
        """Keep image bytes out of the main conversation, logs and task database."""
        timeout = (min(10, self.timeout_seconds), self.timeout_seconds)
        explicit = os.environ.get("JAMES_VISION_MODEL", "").strip() or self.vision_model
        selected = getattr(self, "_vision_model", None)
        if not selected:
            candidates = [explicit or self.model]
            if not explicit:
                response = requests.get(f"{self.api.base_url}/api/tags", timeout=timeout)
                response.raise_for_status()
                candidates.extend(item["name"] for item in response.json().get("models", [])
                                  if isinstance(item, dict) and isinstance(item.get("name"), str))
            for candidate in dict.fromkeys(candidates):
                response = self._post(f"{self.api.base_url}/api/show", json={"model": candidate}, timeout=timeout)
                response.raise_for_status()
                if "vision" in response.json().get("capabilities", []):
                    selected = candidate
                    self._vision_model = selected
                    break
        if not selected:
            return ("Image inspection unavailable: no selected/installed model reports vision support. "
                    "The image was not visually inspected. Set JAMES_VISION_MODEL to an installed vision model.")
        self._status(f"Inspecting {image.path} using vision model {selected}...")
        self._log_model(model=selected, options={"num_predict": 4096}, timeout_seconds=self.timeout_seconds)
        vision_started = time.monotonic()
        response = self._post(
            f"{self.api.base_url}/api/chat", timeout=timeout,
            json={"model": selected, "stream": False,
                  "options": {"num_predict": 4096},
                  "messages": [
                      {"role": "system", "content": load_system_prompt(VISION_SYSTEM_PROMPT_PATH)},
                      {"role": "user", "content": image.question, "images": [image.data]},
                  ]},
        )
        response.raise_for_status()
        payload = response.json()
        self._log("vision", duration_seconds=round(time.monotonic() - vision_started, 3),
                  **self._token_metrics(payload))
        content = payload.get("message", {}).get("content")
        if not isinstance(content, str) or not content.strip():
            return "Error: vision model returned no description; image inspection is inconclusive."
        warning = "\nWarning: vision response hit its token limit; inspection may be incomplete." if payload.get("done_reason") == "length" else ""
        if len(content) > 24000:
            warning += "\nWarning: vision description truncated to 24000 characters."
        return f"IMAGE INSPECTION\nPath: {image.path}\nVision model: {selected}{warning}\n{content[:24000]}"

    def _run_tool(self, tool_call: object, step: int) -> tuple[str, dict[str, object], str]:
        if not isinstance(tool_call, dict):
            return "unknown", {}, "Error: invalid tool call returned by Ollama."
        function = tool_call.get("function")
        if not isinstance(function, dict):
            return "unknown", {}, "Error: tool call has no function object."
        name = function.get("name")
        arguments = function.get("arguments", {})
        if not isinstance(name, str) or name not in self.tools:
            return str(name or "unknown"), {}, f"Error: unknown tool {name!r}."
        if not isinstance(arguments, dict):
            return name, {}, "Error: tool arguments must be a JSON object."
        # Common model spelling variants have identical read-only semantics.
        # Keep conflicting arguments intact so validation rejects ambiguity.
        arguments = dict(arguments)
        tool_started = time.monotonic()
        if name == "read_file":
            for alias, canonical in (("line_start", "start_line"), ("line_end", "end_line")):
                if alias in arguments and canonical not in arguments:
                    arguments[canonical] = arguments.pop(alias)
        if self.callbacks.on_tool_call is not None:
            self.callbacks.on_tool_call(name, arguments)
        try:
            inspect.signature(self.tools[name].function).bind(**arguments)
        except TypeError as error:
            result = (
                f"Error: {error}. Accepted call: "
                f"{name}{inspect.signature(self.tools[name].function)}. "
                "Use only these argument names."
            )
        else:
            try:
                value = self.tools[name].function(**arguments)
                result = self._inspect_image(value) if isinstance(value, ImageInspection) else str(value)
            except Exception as error:
                result = f"Error: {error}"
        if self.callbacks.on_tool_result is not None:
            self.callbacks.on_tool_result(name, result)
        self._log("tool", tool=name, duration_seconds=round(time.monotonic() - tool_started, 3))
        return name, arguments, result

    def run(self, messages: list[dict[str, object]], run: AgentRun) -> str:
        """Mutate ``messages`` with the conversation and complete one agent run."""
        started_at = time.monotonic()
        self._log_directory = run.project_directory
        self._last_log_model = None
        self._log_step = 0
        continuation_reasons: set[str] = set()
        try:
            self._log("start", prompt=run.prompt)
            for step in range(1, self.max_steps + 1):
                self._log_step = step
                model_started = time.monotonic()
                try:
                    response = self._call_ollama(messages)
                except requests.RequestException as error:
                    raise RuntimeError(f"Ollama request failed: {error}") from error
                self._log("response", duration_seconds=round(time.monotonic() - model_started, 3),
                          **self._token_metrics(response))
                message = response.get("message")
                if not isinstance(message, dict):
                    raise RuntimeError("Ollama did not return an assistant message.")
                messages.append(message)
                tool_calls = message.get("tool_calls")
                if not isinstance(tool_calls, list) or not tool_calls:
                    content = message.get("content")
                    if not isinstance(content, str):
                        raise RuntimeError("Ollama final message does not contain text.")
                    if self.auto_continue and INCOMPLETE_FINAL_RE.search(content) and "future_plan" not in continuation_reasons:
                        continuation_reasons.add("future_plan")
                        self._status("Agent described unfinished work; asking it to continue once.")
                        messages.append({"role": "user", "content": AUTO_CONTINUE_PROMPT})
                        continue
                    if self.auto_continue and RAW_UNEXECUTED_PATCH_RE.search(content) and "raw_patch" not in continuation_reasons:
                        continuation_reasons.add("raw_patch")
                        self._status("Agent returned an unexecuted patch payload; asking it to call the tool once.")
                        messages.append({"role": "user", "content": RAW_TOOL_CONTINUE_PROMPT})
                        continue
                    run.status = "completed"
                    run.final_answer = content
                    return content
                self._status(f"Agent requested {len(tool_calls)} tool call(s), step {step}/{self.max_steps}.")
                for tool_call in tool_calls:
                    name, arguments, result = self._run_tool(tool_call, step)
                    run.tool_calls.append(AgentToolCall(step, name, arguments, "completed", result))
                    messages.append({"role": "tool", "tool_name": name, "content": compact_tool_result_for_context(result)})
            raise RuntimeError(f"Agent stopped after {self.max_steps} tool steps without a final response.")
        except BaseException as error:
            run.status = "failed"
            run.error = str(error) or type(error).__name__
            raise
        finally:
            # ``run`` can be rendered or persisted by any caller, independently
            # of whether Ollama completed successfully.
            run.duration_seconds = time.monotonic() - started_at
            self._log("summary", status=run.status, error=run.error,
                      duration_seconds=round(run.duration_seconds, 3), tools=len(run.tool_calls), artifacts=sorted(run.artifacts))
            self._log_directory = None


def review_agent_run(
    run: AgentRun,
    *,
    api: ollama_api,
    model: str,
    scope: ProjectToolScope,
    timeout_seconds: float,
    options: dict[str, int | float],
    think: bool | str | None = None,
    log_enabled: bool = False,
    log_label: str = "agent.review",
) -> str:
    """Review one completed agent run with tools that cannot alter the project."""
    schema_path = Path(__file__).resolve().parent.parent / "assistant" / "tools" / "tool_schema.json"
    review_schema = [
        tool for tool in load_tool_schema(schema_path, "extended")
        if tool["function"]["name"] in REVIEW_TOOL_NAMES
    ]
    available_tools = build_file_tools(scope, ToolPolicy.OBSERVE)
    review_tools = tools_for_schema(review_schema, available_tools)
    evidence = []
    for call in run.tool_calls:
        result = call.result.replace("\r\n", "\n")[:2_000]
        evidence.append(f"- {call.name} (step {call.step}):\n{result}")
    prompt = "\n".join(
        [
            "Review this completed local coding-agent run.",
            f"Original request: {run.prompt}",
            "Artifacts: " + (", ".join(sorted(run.artifacts)) if run.artifacts else "(none reported)"),
            "Tool and test evidence:",
            "\n".join(evidence) if evidence else "(no tool calls)",
            "Inspect artifacts when useful. Do not change anything.",
        ]
    )
    review_run = AgentRun(model, scope.root, ToolPolicy.OBSERVE, prompt)
    engine = AgentEngine(
        api=api,
        model=model,
        tool_schema=review_schema,
        tools=review_tools,
        max_steps=REVIEW_MAX_STEPS,
        log_enabled=log_enabled,
        log_label=log_label,
        timeout_seconds=timeout_seconds,
        options=options,
        think=think,
        auto_continue=False,
        verbose=False,
    )
    return engine.run(
        [{"role": "system", "content": REVIEW_SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
        review_run,
    )
