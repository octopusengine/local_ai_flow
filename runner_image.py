#!/usr/bin/env python3
"""
Simple image flow runner.

Flow files are stored in ./flow/*.txt or can be passed explicitly.

Supported syntax:

    $input = "./src/test1.jpg"
    $seed = 1
    $scale = 0.9

    python cli_image.py -e $input -s $seed -r $scale -t 10

    @for T in 10,15,20,25,30
        python cli_image.py -e $input -s $seed -f test12_08${T}.png -r $scale -t $T
    @endfor

Range syntax is also supported:

    @for T in 10..30 step 5
        python cli_image.py -e $input -s $seed -t $T
    @endfor

Loop over prompt names beginning with a prefix:
    @for D in @prefix("d_")
        $dress = @join("/${D}")
        python cli_image.py -b "$dress"
    @endfor
Names come from prompt_file directories (default ./prom), sorted without
duplicates, without the .txt extension. No matches is an error.
Multiple prefixes match any of the listed prefixes. Each matching name
appears once, even when prefixes overlap. The same applies to @random:
    $M = @random in @prefix("mod_", "mod1_")

Pick one random value each time an assignment executes (also inside loops):
    $D = @random in @prefix("d_")
    $D = @random in d_dress,d_other,d_coat
    $color = @random in "dark pink, glossy","deep blue, metallic",silver
    $C = @random_color
    $T = @random in 10..30 step 5

    $style = @random in (/env_cybga,/mj_cyb,/l_top), (/env_steami,/mj_steam,l_night)
    python cli_image.py -b "$style"

Parenthesized groups are alternatives. One group is drawn per assignment
and its prompt fragments are joined in order. Leading slashes are optional
inside groups. Use the resulting variable directly as prompt text.

An optional quoted first item names a group in both @random and @for.
Use letters, digits, underscores or hyphens. Without a label the first
fragment name is used. The label is excluded from the prompt.
    $style = @random in ("cyb", /env_cybga, @prefix("mod_cyb"), /mj_cyb), ("steam", /env_steami, /mj_steam)
    python cli_image.py -p "$style" -n ./dest/$style_name
Each @prefix inside a selected group draws one fragment independently,
also in @for. Multiple prefixes per draw are supported.

Visit groups in order, with a one-based $style_index for output names:
    @for style in
        (/env_cybga, /mj_cyb),
        (/env_steami, /mj_steam)
        python cli_image.py -p "$style" -n ./dest/style_$style_index
    @endfor
Both @random and @for accept this multiline layout. Separate groups
with commas. For a single @for group use a leading slash on its first
fragment, since (a,b) is also the traditional plain value list.

In addition to @for sources, pick a single PNG/JPG/JPEG path (no recursion):
    $img = @random in @files_in_dir("./src/artifacts")
    $N = @file_name($img)  # ar30.jpeg -> ar30
    python cli_image.py -e $img -p "Render in glass."
Selections may repeat. The cli_image.py -s seed does not seed these choices.

Blank lines and lines beginning with # are ignored.
Use @exit on its own line to stop the entire flow, including nested loops.

Join any number of UTF-8 files and text variables with a single newline:
    $intro = "A realistic photograph."
    $base1 = @join($intro, "./prom/e_male.txt", "./prom/d_bikni.txt")
    $base2 = @join($intro, /p_dance, ./prompts/another.txt, "kresba")

Retarget a subject effect to the architecture in the first reference:
    $raw = @join(/eff_ice)
    $env = @env_effect($raw)

Render a template with required {{name}} parameters in one pass:
    $color = @join(/col_red)
    $dress = @render(/modc_acrylicpleat, color=$color)
    $dress = @render("/${M}", color="deep blue")

Standalone variables and quoted text insert text, except for quoted
prompt names and existing .txt paths. Other arguments are file
paths relative to the runner directory. /name searches the prompt_file array
in cli_image.json in order. Each array entry is a directory.
With no config, /name reads ./prom/name.txt.
File paths may contain variables.
Select merge references without reading their contents:
    $files = @files("./dest/background", "./dest/foreground.png")
    python cli_image.py -m --files $files -p "A graphic." -n ./dest/result
Each path is passed as a separate argument. Paths without an extension use
output.format from cli_image.json. Reference order is preserved.
Load all PNG/JPG/JPEG images directly from a directory (no recursion):
    $refs = @files_in_dir("./src/m1")
    python cli_image.py -m --files $refs -p "A graphic."
Relative directories use the runner directory. Names are sorted ignoring case.
Directory paths may contain variables. Missing or empty directories are errors.
Loop list variables are resolved at runtime without splitting their contents:
    @for B in $base1, $base2, $base3
        python cli_image.py -b "$B" -p "A person."
    @endfor
"""

from __future__ import annotations

import argparse
import json
import random
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from prompt_paths import find_prompt, prompt_entries


ROOT = Path(__file__).resolve().parent
FLOW_DIR = ROOT / "flow"
VERSION = "v0.93"

# Keep runner diagnostics and expanded prompts Unicode-safe on supported terminals.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass


PYTHON_LAUNCHERS = {"python", "python3", "py"}


class FlowError(Exception):
    pass


@dataclass
class Command:
    line_number: int
    text: str


@dataclass
class Assignment:
    line_number: int
    name: str
    value: str


@dataclass
class Exit:
    line_number: int


@dataclass
class ForBlock:
    line_number: int
    variable: str
    values: list[str]
    body: list[object]
    prefix: str | None = None
    grouped: bool = False


Node = Command | Assignment | Exit | ForBlock


# ----------------------------------------------------------------------
# Variables
# ----------------------------------------------------------------------

VARIABLE_RE = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")


def replace_variables(text: str, variables: dict[str, str]) -> str:
    """
    Replace:

        $input
        ${input}

    with values from variables.
    """

    def repl(match: re.Match[str]) -> str:
        name = match.group(1) or match.group(2)

        if name not in variables:
            raise FlowError(f"undefined variable: ${name}")

        value = variables[name]
        if isinstance(value, FileList):
            raise FlowError(f"${name} is a file list; use it as a standalone command argument")
        return value

    return VARIABLE_RE.sub(repl, text)


# ----------------------------------------------------------------------
# FOR values
# ----------------------------------------------------------------------

def parse_prefixes(spec: str, location: str) -> tuple[str, ...]:
    match = re.fullmatch(r"@prefix\s*\((.*)\)", spec)
    args = split_arguments(match[1]) if match else []
    if not args or not all(re.fullmatch(r'''(["'])[A-Za-z0-9_-]+\1''', arg) for arg in args):
        raise FlowError(f'{location}expected @prefix("prefix") or @prefix("first", "second", ...)')
    return tuple(arg[1:-1] for arg in args)


def parse_for_values(spec: str, path: Path | None = None, line_number: int = 0) -> list[str]:
    """
    Parse:

        10,15,20,25,30

    or:

        10..30 step 5

    or:

        10..30
    """

    location = f"{path.name}:{line_number}: " if path is not None else ""
    spec = spec.strip()

    if spec.startswith("@prefix"):
        prefixes = parse_prefixes(spec, location)
        try:
            config_path = ROOT / "cli_image.json"
            config = json.loads(config_path.read_text(encoding="utf-8-sig")) if config_path.exists() else {}
            if not isinstance(config, dict):
                raise ValueError("configuration root must be a JSON object")
            sources = config.get("prompt_file", ["prom"])
            entries = prompt_entries(sources, ROOT)
            directories = entries if isinstance(sources, list) else [entry.parent for entry in entries]
            names = set()
            for directory in directories:
                if not directory.exists():
                    continue
                for candidate in directory.iterdir():
                    if (candidate.is_file() and candidate.suffix == ".txt"
                            and candidate.stem.startswith(prefixes)
                            and re.fullmatch(r"[A-Za-z0-9_-]+", candidate.stem)):
                        names.add(candidate.stem)
        except (OSError, UnicodeError, ValueError) as exc:
            raise FlowError(f"{location}cannot list @prefix prompts: {exc}") from exc
        if not names:
            raise FlowError(f"{location}no prompts match {spec}")
        print(f'{spec}: Loaded {len(names)} matching prompt files.')
        return sorted(names)

    # Optional surrounding parentheses are allowed.
    # Example: @for SEED in (123..150)
    if len(spec) >= 2 and spec[0] == "(" and spec[-1] == ")":
        spec = spec[1:-1].strip()

    if not spec:
        raise FlowError(
            f"{location}empty value list"
        )

    # Comma-separated values:
    #
    #   10,15,20,25,30
    if "," in spec:
        values = [item.strip() for item in spec.split(",")]

        if any(not item for item in values):
            raise FlowError(
                f"{location}invalid value list"
            )

        return values

    # Range:
    #
    #   10..30
    #   10..30 step 5
    match = re.fullmatch(
        r"(-?\d+)\.\.(-?\d+)(?:\s+step\s+(-?\d+))?",
        spec,
        re.IGNORECASE,
    )

    if match:
        start = int(match.group(1))
        end = int(match.group(2))
        step_text = match.group(3)

        if step_text is None:
            step = 1 if end >= start else -1
        else:
            step = int(step_text)

            if step == 0:
                raise FlowError(
                    f"{location}step cannot be zero"
                )

            if start < end and step < 0:
                raise FlowError(
                    f"{location}step must be positive"
                )

            if start > end and step > 0:
                raise FlowError(
                    f"{location}step must be negative"
                )

        values = []

        if step > 0:
            current = start
            while current <= end:
                values.append(str(current))
                current += step
        else:
            current = start
            while current >= end:
                values.append(str(current))
                current += step

        return values

    # Single value is also allowed:
    #
    #   @for T in 10
    return [spec]


# ----------------------------------------------------------------------
# Flow parser
# ----------------------------------------------------------------------

def strip_html_comments(text: str) -> str:
    """Remove closed HTML comments, preserving line numbers and word boundaries."""
    return re.sub(
        r"<!--.*?-->",
        lambda match: " " + "\n" * match.group(0).count("\n"),
        text,
        flags=re.DOTALL,
    )


def read_flow_text(path: Path) -> str:
    """Decode flow/prompt text, then remove HTML comments without changing line numbers."""

    data = path.read_bytes()

    # Preferred encoding. UTF-8-SIG also handles files with a BOM.
    try:
        return strip_html_comments(data.decode("utf-8-sig"))
    except UnicodeDecodeError:
        pass

    # If UTF-8 fails, prefer CP1250 for Czech Windows text; MacRoman is last.
    for encoding in ("cp1250", "cp1252", "mac_roman"):
        try:
            text = data.decode(encoding)
            print(f"Warning: {path.name} is not UTF-8; using {encoding}.")
            return strip_html_comments(text)
        except UnicodeDecodeError:
            continue

    raise FlowError(
        f"cannot decode {path}; save the flow as UTF-8"
    )


def parse_flow(path: Path) -> list[Node]:
    try:
        lines = read_flow_text(path).splitlines()
    except OSError as exc:
        raise FlowError(f"cannot read {path}: {exc}") from exc

    root: list[Node] = []
    stack: list[list[Node]] = [root]
    for_stack: list[ForBlock] = []

    remaining = iter(enumerate(lines, start=1))
    for line_number, raw_line in remaining:
        line = raw_line.strip()

        if not line:
            continue

        if line.startswith("#"):
            continue

        header = re.fullmatch(r"(?:@for\s+\w+|\$\w+\s*=\s*@random)\s+in(?:\s+(\(.*))?", line, re.I)
        if header:
            while line.endswith(",") or line.lower().endswith(" in"):
                part = next((s.strip() for _, s in remaining
                             if s.strip() and not s.lstrip().startswith("#")), "")
                if not part.startswith("("):
                    raise FlowError(f"{path.name}:{line_number}: expected another fragment group")
                line += " " + part

        if line.lower() == "@exit":
            stack[-1].append(Exit(line_number=line_number))
            continue

        # --------------------------------------------------------------
        # Variable assignment
        #
        # $input = "./src/test1.jpg"
        # $seed = 123
        # --------------------------------------------------------------

        assignment_match = re.fullmatch(
            r"\$([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*",
            line,
        )

        if assignment_match:
            name = assignment_match.group(1)
            value = assignment_match.group(2)

            node = Assignment(
                line_number=line_number,
                name=name,
                value=value,
            )

            stack[-1].append(node)
            continue

        # --------------------------------------------------------------
        # @for
        #
        # @for T in 10,15,20,25,30
        # @for T in 10..30 step 5
        # --------------------------------------------------------------

        if line.startswith("@for "):
            match = re.fullmatch(
                r"@for\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\s+(.+)",
                line,
                re.IGNORECASE,
            )

            if not match:
                raise FlowError(
                    f"{path.name}:{line_number}: "
                    "expected '@for NAME in VALUES'"
                )

            variable = match.group(1)
            value_spec = match.group(2)

            grouped = value_spec.startswith("(") and (
                ")" in value_spec[:-1] or value_spec[1:].lstrip().startswith(("/", '"', "'"))
            )
            if grouped:
                try:
                    values = split_fragment_groups(value_spec, "@for")
                except FlowError as exc:
                    raise FlowError(f"{path.name}:{line_number}: {exc}") from exc
            else:
                values = parse_for_values(value_spec, path, line_number)

            block = ForBlock(
                line_number=line_number,
                variable=variable,
                grouped=grouped,
                values=values,
                body=[],
                prefix=value_spec.strip() if value_spec.strip().startswith("@prefix") else None,
            )

            stack[-1].append(block)

            stack.append(block.body)
            for_stack.append(block)

            continue

        # --------------------------------------------------------------
        # @endfor
        # --------------------------------------------------------------

        if line.lower() == "@endfor":
            if not for_stack:
                raise FlowError(
                    f"{path.name}:{line_number}: "
                    "unexpected '@endfor'"
                )

            stack.pop()
            for_stack.pop()

            continue

        # --------------------------------------------------------------
        # Normal command
        # --------------------------------------------------------------

        stack[-1].append(
            Command(
                line_number=line_number,
                text=line,
            )
        )

    if for_stack:
        block = for_stack[-1]

        raise FlowError(
            f"{path.name}:{block.line_number}: "
            "missing '@endfor'"
        )

    return root


# ----------------------------------------------------------------------
# Command expansion
# ----------------------------------------------------------------------

def expand_command(
    command: str,
    variables: dict[str, str],
) -> str:
    return replace_variables(command, variables)


# ----------------------------------------------------------------------
# Command execution
# ----------------------------------------------------------------------

def strip_outer_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def evaluate_assignment(value: str, variables: dict[str, str], target: str | None = None) -> str:
    value = strip_outer_quotes(value)
    if value.startswith("@render"):
        return render_template(value, variables)
    if value.startswith("@file_name"):
        match = re.fullmatch(r"@file_name\s*\((.*)\)", value)
        if not match or not VARIABLE_RE.fullmatch(match[1].strip()):
            raise FlowError("expected @file_name($variable)")
        path = replace_variables(match[1].strip(), variables)
        stem = Path(path.replace("\\", "/")).stem
        if not stem or stem == "..":
            raise FlowError("@file_name requires a file path")
        return stem
    if value.startswith("@env_effect"):
        token = value.removeprefix("@env_effect").strip()
        if not (token.startswith("(") and token.endswith(")")
                and VARIABLE_RE.fullmatch(token[1:-1].strip())):
            raise FlowError("expected @env_effect($variable)")
        effect = replace_variables(token[1:-1].strip(), variables).strip()
        effect = re.sub(r"^\**EFFECT:\**\s*", "", effect, flags=re.I)
        if not effect:
            raise FlowError("empty environment effect")
        return re.sub(r"\bsubject\b", "architecture", effect, flags=re.I)
    if value == "@random_color":
        return f"#{random.randrange(1 << 24):06X}"
    if value.startswith("@random"):
        match = re.fullmatch(r"@random\s+in\s+(.*)", value)
        if not match:
            raise FlowError('expected @random in VALUES')
        source = match.group(1).strip()
        if source.startswith("("):
            groups = split_fragment_groups(source, "@random")
            label, names = fragment_names(random.choice(groups), variables, "@random")
            prompt = join_fragments(f"@join({names})", variables)
            if target:
                variables[target + "_name"] = label
            return prompt
        if source.startswith("@files_in_dir"):
            return random.choice(evaluate_assignment(source, variables))
        if "," in source and not source.startswith("@prefix"):
            values = split_arguments(source, quote_at_start_only=True)
            if not all(values):
                raise FlowError("invalid value list")
        else:
            values = parse_for_values(source)
        # Resolve each item separately, preserving commas inside variable values.
        return random.choice([replace_variables(strip_outer_quotes(item), variables)
                              for item in values])
    if value.startswith("@files_in_dir"):
        match = re.fullmatch(r"@files_in_dir\s*\((.*)\)", value)
        if not match:
            raise FlowError('expected @files_in_dir("./src")')
        try:
            tokens = shlex.split(match.group(1))
        except ValueError as exc:
            raise FlowError(f"invalid @files_in_dir argument: {exc}") from exc
        if len(tokens) != 1:
            raise FlowError("@files_in_dir requires one directory path")
        directory_name = replace_variables(tokens[0], variables)
        if not directory_name.strip():
            raise FlowError("@files_in_dir contains an empty directory path")
        directory = Path(directory_name)
        if not directory.is_absolute():
            directory = ROOT / directory
        try:
            paths = sorted(
                (path for path in directory.iterdir()
                 if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg"}),
                key=lambda path: (path.name.casefold(), path.name),
            )
        except OSError as exc:
            raise FlowError(f"cannot read @files_in_dir directory {directory_name}: {exc}") from exc
        if not paths:
            raise FlowError(f"@files_in_dir found no PNG/JPG/JPEG images in {directory_name}")
        return FileList([str(path) for path in paths])
    if value.startswith("@files"):
        match = re.fullmatch(r"@files\s*\((.*)\)", value)
        if not match:
            raise FlowError("expected @files(file1, $variable, ...)")
        lexer = shlex.shlex(match.group(1), posix=True, punctuation_chars=",")
        lexer.whitespace_split = True
        lexer.commenters = ""
        try:
            tokens = list(lexer)
        except ValueError as exc:
            raise FlowError(f"invalid @files arguments: {exc}") from exc
        if not tokens or len(tokens) % 2 == 0 or any(
            token != "," if index % 2 else token.startswith(",")
            for index, token in enumerate(tokens)
        ):
            raise FlowError("@files requires a comma-separated list of paths")
        paths = [replace_variables(token, variables) for token in tokens[::2]]
        if any(not path.strip() for path in paths):
            raise FlowError("@files contains an empty path")
        return FileList(paths)
    if not value.startswith("@join"):
        return replace_variables(value, variables)
    return join_fragments(value, variables)


def split_fragment_groups(source: str, directive: str) -> list[str]:
    groups = []
    for group in split_arguments(source, nested=True):
        if not (group.startswith("(") and group.endswith(")")):
            raise FlowError(f"invalid {directive} group: {group!r}")
        for item in split_arguments(group[1:-1], nested=True):
            if item.startswith("@prefix"):
                parse_prefixes(item, f"{directive}: ")
            elif not item or "(" in item or ")" in item:
                raise FlowError(f"invalid {directive} group: {group!r}")
        groups.append(group[1:-1])
    return groups


def fragment_names(group: str, variables: dict[str, str], directive: str) -> tuple[str, str]:
    items = split_arguments(group, nested=True)
    label = None
    if items[0].startswith(("'", '"')):
        match = re.fullmatch(r'''(["'])([\w-]+)\1''', items.pop(0))
        if not match or not items:
            raise FlowError(f"invalid {directive} group: expected a quoted name and fragments")
        label = match[2]
    fragments = []
    for item in items:
        if item.startswith("@prefix"):
            fragments.append("/" + random.choice(parse_for_values(item)))
            continue
        name = replace_variables(item.strip(), variables)
        if not re.fullmatch(r"/?[A-Za-z0-9_-]+", name):
            raise FlowError(f"invalid {directive} fragment: {item!r}")
        fragments.append("/" + name.lstrip("/"))
    return label or fragments[0][1:], ",".join(fragments)


def split_arguments(body: str, *, nested: bool = False,
                    quote_at_start_only: bool = False) -> list[str]:
    """Split only at unquoted commas, retaining quotes for shlex."""
    arguments = []
    current = []
    quote = None
    escaped = False
    depth = 0
    for char in body:
        if escaped:
            current.append(char)
            escaped = False
        elif quote and char == "\\":
            current.append(char)
            escaped = True
        elif char == quote:
            current.append(char)
            quote = None
        # In free-form @random text, apostrophes in words like don't are literal.
        elif char in ('"', "'") and (not quote_at_start_only or not "".join(current).strip()):
            current.append(char)
            quote = char
        elif nested and quote is None and char in "()":
            depth += 1 if char == "(" else -1
            current.append(char)
        elif char == "," and quote is None and depth == 0:
            arguments.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    arguments.append("".join(current).strip())
    return arguments


def render_template(value: str, variables: dict[str, str]) -> str:
    match = re.fullmatch(r"@render\s*\((.*)\)", value)
    if not match:
        raise FlowError('expected @render(/fragment, color="red")')
    source, *args = split_arguments(match.group(1))
    try:
        names = shlex.split(source)
    except ValueError as exc:
        raise FlowError(f"@render: {exc}") from exc
    if len(names) != 1:
        raise FlowError("@render requires one /fragment name")
    name = replace_variables(names[0], variables)
    if not re.fullmatch(r"/[A-Za-z0-9_-]+", name):
        raise FlowError("@render requires a /fragment name")
    template = join_fragments(f"@join({name})", variables)
    params = {}
    for arg in args:
        key, sep, raw = arg.partition("=")
        key = key.strip()
        if not sep or not re.fullmatch(r"[A-Za-z_]\w*", key) or key in params:
            raise FlowError(f"@render {name}: invalid or duplicate argument {arg}")
        try:
            tokens = shlex.split(raw)
        except ValueError as exc:
            raise FlowError(f"@render {name}: {exc}") from exc
        if len(tokens) != 1:
            raise FlowError(f"@render {name}: expected one value for {key}")
        params[key] = replace_variables(tokens[0], variables).strip()
        if not params[key]:
            raise FlowError(f"@render {name}: empty {key}")
    slot = re.compile(r"{{\s*([A-Za-z_]\w*)\s*}}")
    required = set(slot.findall(template))
    if required != params.keys():
        raise FlowError(f"@render {name}: missing {sorted(required - params.keys())}, "
                        f"unknown {sorted(params.keys() - required)}")
    return slot.sub(lambda m: params[m[1]], template)


def join_fragments(value: str, variables: dict[str, str]) -> str:
    match = re.fullmatch(r"@join\s*\((.*)\)", value)
    if not match:
        raise FlowError("expected @join(file1, $variable, ...)")
    arguments = split_arguments(match.group(1))
    if arguments == [""]:
        raise FlowError("@join requires a comma-separated list of files or variables")
    if any(not argument for argument in arguments):
        raise FlowError("@join contains an empty argument")
    contents = []
    for argument in arguments:
        try:
            tokens = shlex.split(argument)
        except ValueError as exc:
            raise FlowError(f"invalid @join arguments: {exc}") from exc
        if len(tokens) != 1:
            raise FlowError("@join arguments must be separated by commas")
        token = tokens[0]
        if VARIABLE_RE.fullmatch(token):
            text = replace_variables(token, variables).strip()
            if not text:
                raise FlowError(f"@join variable is empty: {token}")
        elif argument.startswith(('"', "'")):
            # Quoted text is normally literal, but a quoted /name that becomes
            # a prompt shorthand after variable expansion (e.g. "/${P}")
            # should load the matching prompt fragment's contents.
            expanded = replace_variables(token, variables).strip()
            if not expanded:
                raise FlowError("@join text is empty")
            if re.fullmatch(r"/[A-Za-z0-9_-]+", expanded):
                try:
                    config_path = ROOT / "cli_image.json"
                    if config_path.exists():
                        config = json.loads(config_path.read_text(encoding="utf-8-sig"))
                        if not isinstance(config, dict):
                            raise ValueError("configuration root must be a JSON object")
                        sources = config.get("prompt_file", ["prom"])
                    else:
                        sources = ["prom"]
                    path = find_prompt(sources, ROOT, expanded[1:])
                    text = read_flow_text(path).strip()
                except (OSError, UnicodeError, ValueError) as exc:
                    raise FlowError(f"cannot read @join prompt {expanded}: {exc}") from exc
                if not text:
                    raise FlowError(f"@join prompt is empty: {expanded}")
            elif expanded.lower().endswith(".txt") and (ROOT / expanded).is_file():
                try:
                    text = read_flow_text(ROOT / expanded).strip()
                except (OSError, UnicodeError) as exc:
                    raise FlowError(f"cannot read @join file {expanded}: {exc}") from exc
                if not text:
                    raise FlowError(f"@join file is empty: {expanded}")
            else:
                text = expanded
        else:
            expanded = replace_variables(token, variables).strip()
            if re.fullmatch(r"/[A-Za-z0-9_-]+", expanded):
                try:
                    config_path = ROOT / "cli_image.json"
                    if config_path.exists():
                        config = json.loads(config_path.read_text(encoding="utf-8-sig"))
                        if not isinstance(config, dict):
                            raise ValueError("configuration root must be a JSON object")
                        sources = config.get("prompt_file", ["prom"])
                    else:
                        sources = ["prom"]
                    path = find_prompt(sources, ROOT, expanded[1:])
                except (OSError, ValueError) as exc:
                    raise FlowError(f"cannot read @join file {expanded}: {exc}") from exc
            else:
                path = Path(expanded)
                if not path.is_absolute():
                    path = ROOT / path
            try:
                text = read_flow_text(path).strip()
            except (OSError, UnicodeError) as exc:
                raise FlowError(f"cannot read @join file {path}: {exc}") from exc
            if not text:
                raise FlowError(f"@join file is empty: {path}")
        contents.append(text)
    return "\n".join(contents)


class FileList(list):
    """Paths expanded as separate subprocess arguments, without shell parsing."""


def run_command(
    command: str,
    variables: dict[str, str],
    dry_run: bool,
    flow_path: Path,
    line_number: int,
) -> None:

    try:
        # Parse first so prompt quotes and newlines remain literal content.
        parts = []
        for part in shlex.split(command):
            match = VARIABLE_RE.fullmatch(part)
            value = variables.get(match.group(1) or match.group(2)) if match else None
            if isinstance(value, FileList):
                parts.extend(value)
            else:
                parts.append(replace_variables(part, variables))
    except ValueError as exc:
        raise FlowError(
            f"{flow_path.name}:{line_number}: "
            f"invalid command: {exc}"
        ) from exc

    if not parts:
        return

    # Use the same Python interpreter that runs runner_image.py.
    if parts[0] in PYTHON_LAUNCHERS:
        parts[0] = sys.executable

    print()
    print(f"[line {line_number}]")
    print("$", " ".join(shlex.quote(part) for part in parts))

    if dry_run:
        return

    try:
        result = subprocess.run(
            parts,
            cwd=ROOT,
        )
    except OSError as exc:
        raise FlowError(
            f"{flow_path.name}:{line_number}: "
            f"cannot execute command: {exc}"
        ) from exc

    if result.returncode != 0:
        raise FlowError(
            f"{flow_path.name}:{line_number}: "
            f"command failed with exit code {result.returncode}"
        )


# ----------------------------------------------------------------------
# Node execution
# ----------------------------------------------------------------------

def execute_nodes(
    nodes: list[Node],
    variables: dict[str, str],
    dry_run: bool,
    flow_path: Path,
) -> bool:
    """Execute nodes; return True when @exit stops the entire flow."""

    for node in nodes:

        if isinstance(node, Exit):
            if dry_run:
                print(f"[line {node.line_number}] @exit")
            return True

        # --------------------------------------------------------------
        # Assignment
        # --------------------------------------------------------------

        if isinstance(node, Assignment):
            try:
                value = evaluate_assignment(node.value, variables, node.name)
            except FlowError as exc:
                raise FlowError(f"{flow_path.name}:{node.line_number}: {exc}") from exc

            variables[node.name] = value

            if dry_run:
                print(f"[line {node.line_number}] ${node.name} = {value}")

            continue

        # --------------------------------------------------------------
        # Command
        # --------------------------------------------------------------

        if isinstance(node, Command):
            run_command(
                node.text,
                variables,
                dry_run,
                flow_path,
                node.line_number,
            )

            continue

        # --------------------------------------------------------------
        # FOR block
        # --------------------------------------------------------------

        if isinstance(node, ForBlock):

            for iteration, value in enumerate(node.values, start=1):
                loop_variables = dict(variables)

                try:
                    if node.grouped:
                        label, names = fragment_names(value, variables, "@for")
                        loop_variables[node.variable + "_name"] = label
                        resolved_value = join_fragments(f"@join({names})", variables)
                        loop_variables[node.variable + "_index"] = str(iteration)
                    else:
                        resolved_value = replace_variables(value, variables)
                except FlowError as exc:
                    raise FlowError(f"{flow_path.name}:{node.line_number}: {exc}") from exc
                loop_variables[node.variable] = resolved_value

                if node.prefix is not None:
                    print(
                        f"\n[for {node.variable}={resolved_value} "
                        f"{iteration}/{len(node.values)}]",
                        flush=True,
                    )
                elif dry_run:
                    print(
                        f"\n[for {node.variable}={resolved_value}]"
                    )

                if execute_nodes(
                    node.body,
                    loop_variables,
                    dry_run,
                    flow_path,
                ):
                    return True

            continue

        raise FlowError(
            f"internal error: unknown node type {type(node)}"
        )

    return False


# ----------------------------------------------------------------------
# Flow discovery
# ----------------------------------------------------------------------

def find_flow(name: str | None) -> Path:
    if name:
        path = Path(name)

        if not path.suffix:
            path = path.with_suffix(".txt")

        if not path.is_absolute():
            path = ROOT / path

        if not path.exists():
            flow_candidate = FLOW_DIR / path.name

            if flow_candidate.exists():
                path = flow_candidate

        if not path.exists():
            raise FlowError(f"flow file not found: {path}")

        return path

    FLOW_DIR.mkdir(exist_ok=True)

    flows = sorted(FLOW_DIR.glob("*.txt"))

    if not flows:
        raise FlowError(
            f"no .txt flow files found in {FLOW_DIR}"
        )

    return flows[0]


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Simple Python image flow runner"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")

    parser.add_argument(
        "flow",
        nargs="?",
        help="flow file, e.g. test3.txt",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show commands without executing them",
    )

    args = parser.parse_args()

    try:
        flow_path = find_flow(args.flow)

        print(f"Runner: {VERSION}")
        print(f"Flow: {flow_path}")

        nodes = parse_flow(flow_path)

        variables: dict[str, str] = {}

        execute_nodes(
            nodes,
            variables,
            args.dry_run,
            flow_path,
        )

        print()
        print("Done.")

        return 0

    except FlowError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
