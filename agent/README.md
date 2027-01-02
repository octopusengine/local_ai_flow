# Agents in James

This directory documents the agent-oriented workflow in this repository. James
is the local terminal host: it starts a scoped agent session, supplies only the
tools chosen for that session, records the result through the normal local
workflow, and keeps interactive choices local to the running Cowork session.

![Cowork agent workflow](agents1.png)

For the James menu as a whole, see [James README](../james/README.md). The
larger Cowork roadmap is [todo_cowork_cz.md](../james/todo_cowork_cz.md), and
the broader agent backlog is [todo_agent_cz.md](../assistant/spec/todo_agent_cz.md).

## Current agent profiles

Cowork reads the declarative profiles in [agents.json](agents.json).
Each profile chooses a label, Ollama model, generation options, and a named
tool profile. Options omitted from a profile inherit from
[cli_agent.json](../cli_agent.json).
Hardware model defaults live in `james/james.json` under `hardware_profiles`.
The persisted `hardware` key selects the profile through James → Setup → hardware.
Each profile declares `model` and `chat_task`; optional `cowork_models` maps agent
IDs to model exceptions. CPU 16 GB uses Qwen 3.5, CPU 32 GB uses Qwen 3.8;
Mac 36 GB assigns [Inkling 2 Mini](../assistant/models/inkling-2-mini.md) to `code64` and `image_prompter`, and [Muse Glimmer](../assistant/models/muse-glimmer-1.5.md) to `code_muse` and `super`. The single `image_prompter` uses `image_prompter_contexts` in each hardware profile. Unlisted models use 16K.
Chat and Cowork apply these defaults when opened. Manual model/task selections
remain local to that session. Agent `model` fields remain fallback values for
older James configurations without `hardware_profiles`.
Each profile also declares `system_prompt_files`: a non-empty list of instruction
file paths relative to `agents.json`. James loads and joins these files in the
listed order. Missing or empty files are reported as configuration errors.
Instruction documents use Markdown (`.md`): `Role` defines the agent's purpose,
and `Skills` describes its capabilities and working rules. These headings are
prompt structure; actual tool access remains controlled by the `tools` profile.
For example, Artist uses `["cowork_coding.md", "cowork_artist.md"]` to
combine shared file/tool instructions with its specialization. Musician uses
only `["cowork_musician.md"]`; its workflow saves compositions without code validation.
Keep prompts concise for small local models: the shared Coding and Nostr files
target at most 1.5 kB each; specialized files add only role-specific rules.
This README is documentation and is not sent to models. `setup-info` shows
instruction paths. Start a new agent session after editing instructions;
an ongoing conversation retains its initial system prompt.
An optional profile field `think` accepts `true`, `false`, `low`, `medium`, or
`high` and is forwarded to Ollama independently of generation options. If a
server explicitly rejects the thinking setting with HTTP 400/422, the session
retries once without it, reporting that the model default will apply. Other
request errors are not retried this way. An omitted `think` is sent as `false`;
verbose output only controls streaming/display and never enables thinking.
The subsequent review receives the same thinking setting as the main run.

- **Light AGENT session** is intended for short local assistance with a small,
  general-purpose tool set.
- **Coding session** uses extended tools for project analysis, edits and verification. On mac36 code uses GPT-OSS (16K), code32 uses Qwen (32K) and code64 uses Inkling (256K context, 32K output) with extended_plus. Both code32 and code64 use [cowork_coding32.md](cowork_coding32.md).

  **Coding session 128** uses a 128K window. All four coding sessions read
  `coding_instructions` from the selected hardware profile in `james/james.json`.
  `compact` (default) uses the catalog prompt. `extended` appends
  [coding workflows](cowork_coding_extended.md) for one-shot, interactive
  and Cowork plan work. This setting leaves the model, context size, tools
  and permissions unchanged. The four coding profiles allow 16, 32, 64
  and 128 model steps per request respectively, including the final reply.
  The header shows this limit as `st`. Set `max_steps` on an agent in
  `agents.json` or omit it to inherit the value from `cli_agent.json`. Setup-info lists the active prompt files.
- **Agent working with hardware** is a deliberately restricted local agent for
  configured external hardware plus safe project inspection and diagnostics.
  It can obtain local date/time and run the fixed network diagnostic, but it
  cannot open a shell, execute arbitrary Python, read `.env`, or issue raw BLE
  commands.

- **Agent image prompter** creates and edits English Nano Banana / Qwen Image
  prompts in `.txt` files, extracts requested fragments, and makes reusable
  templates with placeholders such as `[subject]` and `[color]`. It uses
  `inkling-2-mini:26b-a5b-nvfp4` with a 64K context and the text-only `image_prompter` tool
  profile. Instructions: [cowork_image_prompter.md](cowork_image_prompter.md).
  Examples: create `forest.txt`; edit only its lighting; extract the camera
  fragment into `camera.txt`; generalize its subject/color into `template.txt`.
  This agent has independent, extended instructions based on Chat `/ip`.
  Chat `/ip` remains a concise prompt creator; the agent also edits, extracts,
  generalizes, reads, saves and verifies project prompt files.
- **Agent artist** works with files and HTML, specializing in SVG artwork.
- **Agent musician** works with files, specializing in Sonic Pi Ruby and MIDI.
  Both creative profiles default to `qwen3.5:latest`. Artist uses extended tools.
  Musician uses the `musician` profile: session metadata, directory listing,
  text reading/search, file metadata, text-file writing and exact single-fragment
  replacement (`replace_text`). It has no patch, execution or browser tools.
  It can confirm saved content by reading it, but cannot run compositions or
  generate binary MIDI with this text-only tool set.

Artist extends the shared instructions with [cowork_artist.md](cowork_artist.md).
Musician has standalone instructions in [cowork_musician.md](cowork_musician.md).
The shared Coding and Light-agent instructions are in
[cowork_coding.md](cowork_coding.md). The hardware agent uses
[mcp_hardware.md](mcp_hardware.md). The Nostr profile combines the common
policy in [mcp_nostr.md](mcp_nostr.md) with bounded chat and polling rules in
[mcp_nostr_chat.md](mcp_nostr_chat.md). James and `cli_agent.py` read the
shared Coding instructions from the same document.

For Nostr, every contact in `data_nostr/friends.json` is trusted in both
directions: it can receive a user-requested direct message and its incoming
messages are visible to the agent. `stream.allowed` in `cli_nostr.json` is
independent: it only chooses non-friend public authors observed by
`--follow-stream`; it never grants direct-message access.

The exact tool definitions and profile membership are the source of truth in
[assistant/tools/tool_schema.json](../assistant/tools/tool_schema.json). The
runtime combines [core tools](../lib/wrapp_agent.py), [web and system tools](../lib/extended_plus.py) and [Super tools](../lib/super_tools.py). Draft always asks before writes and commands.

## Agent loop

An agent session follows a bounded local loop:

```text
user request
  -> selected Cowork profile and system instructions
  -> local Ollama response
  -> zero or more allowlisted tool calls
  -> tool results returned to the model
  -> final answer and local run record
```

The loop has a maximum step count and a tool policy. A tool result is evidence,
not an instruction: the model must continue only from the user's request and
the trusted local tool contract. Coding sessions may use editing and
verification tools according to their policy. Hardware sessions avoid automatic
continuation and review passes because another physical action must not be
silently repeated.

Session settings such as selected model, project, tool policy, and recent turns
exist only while Cowork is open. The profile files remain the reusable starting
configuration for the next session.

Cowork starts from `project.json` (not Chat's temporary project). `set project`
changes only the selected agent's session; other agents keep their own project.
Plans use the Code session's project. File tools, command working directories,
screenshots, review and `log.txt` use that session directory. File tools reject
escaping paths; shell/Python execution is not an operating-system sandbox.

One-shot, interactive and plan runs share the `james.cowork.<agent>` log label;
review uses its `.review` suffix. Profile `log` controls these logs independently
of shared `db`. Completed runs go to James's configured `main_db`, labeled with
the actual project, `cowork_<agent>` task and `parameters.agent_id`. Plan preparation
uses `cowork_plan_prepare` and appears in Code's recent runs. Failed runs are logged
when logging is enabled; they are not inserted as completed DB results. Older
`cowork_code` rows remain unchanged and may contain other agents' historical runs.
`setup-info` displays the active project, log path and DB destination.

## MCP services and agent tools

MCP services are independent local modules, not an unrestricted back door into
an agent session. James exposes them under **MCP base**, **MCP hardware**, and
**MCP Nostr**. A missing optional module reports the files to install or add
and does not stop James or other modules.

The hardware MCP server is [mcp/hw_mcp_server.py](../mcp/hw_mcp_server.py) with
[mcp/hw_server.json](../mcp/hw_server.json). It provides only two named tools:

- `hardware_list_devices` returns the public device/action catalog without
  connecting to hardware.
- `hardware_run_action(device_id, action_id)` validates both names against
  `devices.json` and runs exactly one agent-enabled action.

The hardware Cowork profile uses the same allowlist layer as this MCP server;
it is intentionally not given a generic MCP client, shell, raw BLE writer,
UUID, payload, device address, or secret. That keeps a single capability
boundary for manual BLE diagnostics, MCP, and agent work. The detailed design,
test history, and safety checklist are in
[agent_mcp_hw_cz.md](../assistant/spec/agent_mcp_hw_cz.md).

For the Base MCP service and command-line testing, see
[mcp/mcp.md](../mcp/mcp.md), [mcp/mcp2_cz.md](../mcp/mcp2_cz.md), and
[cli_mcp.py](../cli_mcp.py). MCP configuration and dependency management stay
separate from the agent profile so that a new clone can use Light or Coding
sessions even when optional BLE or future Nostr support is absent.

## Working principles

- Prefer the smallest profile that can complete the requested work.
- Treat `tool_schema.json` and `devices.json` as capability boundaries, not as
  prompts for the model to work around.
- Let explicit, named actions express external side effects; do not infer raw
  transport commands from project files or user prose.
- Keep secrets local. Agent file tools reject `.env` sources, and hardware/MCP
  results do not return authentication values.
- Use RAG for retrieved local document context and MCP for separately hosted
  capabilities. They complement the agent loop but do not replace its tool
  policy.

For the RAG workflow, see [rag_wiki/cli_vector.md](../rag_wiki/cli_vector.md)
and the RAG section of [James README](../james/README.md#rag).

### mac36 code64
James selects extended_plus for this pair only. It adds system_datetime,
system_info, network_ping, bitcoin_price (CoinPaprika USD/EUR/CZK),
http_get (raw text) and web_fetch (page text). BTC quotes use a fixed endpoint without confirmation.
For HTTP tools paste a complete public URL separated by whitespace in the
current interactive or one-shot request. No redirects, link crawling, browser
subresources or plan-generated URL permissions. Limit 512 KiB, ports 80/443.
Existing local command execution is not a network sandbox.

### Super agent 27
The first Cowork entry (super) uses all [61 tools](../doc_ollama_james/james_tools.md). Use /db ID to read one archived task, /cmd for shortcuts, /skills to list local SKILL.md packages, /skill NAME for the session or $NAME for one request. Use /docs, /help TOPIC and /faq TOPIC for read-only support from [configured sources](documentation.json). Choose select RAG or /rag to search a local wiki. On mac36 it uses
[Muse Glimmer](../doc_ollama_james/super_agent27_cz.md), 256K context, 32K output, high thinking and 128 steps.
Other hardware uses its configured default model. Model support varies.
The inspect_data tool reads local UTF-8 data and SVG up to 2 MB. For YAML
use PyYAML from requirements.txt. The extended_plus web restrictions apply.
When processing the inbox, pending direct requests from friends verified by key
have console permissions, including exact URLs in the current interactive turn.
Sync, reads, BTC quotes and local handling records need no confirmation.
Configured agent_allowed hardware actions and Nostr messages to verified friends run without interactive confirmation. Observe mode still blocks them.
In an interactive Super session, /nostr on enables background reception of new verified messages. A green You: prompt indicates a responding relay. /nostr status shows listener state and relay count. /nostr off, changing projects or exiting stops it. /nostr processes one pending batch and /nostr last explicitly repeats the latest request.
