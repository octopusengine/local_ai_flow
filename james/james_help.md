# James help

## Navigation

Run `python james.py` from the project root with Ollama running.
The main menu reacts to the highlighted key without Enter; `q` quits.
In selection menus, use Up/Down and Enter. `b` or Space returns from
menus and document pages. In text prompts, follow the displayed controls.

## Chat

Type a message and press Enter. These commands help you get started:

- `/hlp` shows Chat controls; `/cmd` shows the localized prompt-command catalog.
- `/bye` returns to the main menu; `/clr` starts a fresh conversation context.
- `/mod MODEL` changes the model; `/lng cz` changes the Chat language for this session.
- `/bot holly` loads `bot/holly.json`, replacing active bot settings while preserving history, sources and the context window. `/bot` lists bots; `/task TASK.json` switches back to a task.
- `/bot NAME` also appends the introduction from `bot/NAME.md` to persistent chat context when the file exists and is non-empty. Missing Markdown is skipped.
- Bot JSON supports `"sc": ["brief", "md"]` for automatic short commands and `"short_commands": {"custom": "Instruction"}` for a local `/custom` command. Holly includes `/hlasku TOPIC`. Chat controls output through `chat_reply.txt`; bots need no `default_output_file`.
- `/add FILE` adds a project text file; `/url URL` adds readable web-page text.
- `/ctx` shows context size; `/src` lists attached sources.
- `/voice` records and submits a voice prompt; `/say` reads the latest reply aloud.
- `/cam` captures an image; `/ocr` extracts its text; `/img` adds an image description and enables follow-up vision chat.
- `/rag NAME` selects a knowledge base; `/ask FILTER :: QUESTION` retrieves relevant chunks and asks the question.

Prompt shortcuts can begin a message, for example `/eli5 Explain gravity`.
See `/hlp` for the full command list and file arguments. Project files are
resolved within the active project; `/proj` shows its settings.

[Muse Glimmer 1.5](../assistant/models/muse-glimmer-1.5.md) · [Inkling 2 Mini](../assistant/models/inkling-2-mini.md) · [Flow → BATCH](../flows/flow_batch_mac_muse_inkling_16k_cz.txt)

### Muse Glimmer on Mac

Select MAC 36 GB (`mac36`) under Setup → hardware. Check that
Setup → models lists `muse-glimmer-1.5:30b` in Ollama.

In Chat, `/task` lists tasks. Selecting one sets the model and limits
for this session. The `/mod` command changes only the model.

- `/task task_muse.json` sets a 16K window and allows 2048 output tokens.
- `/task task_muse_8k.json` keeps 16K and allows 8192 output tokens.
- For longer inputs use `/task task_muse_64k_ctx.json`,
  `/task task_muse_256k_ctx.json` or `/task task_muse_1024k_ctx.json`.
  All three allow 8192 output tokens.

To change future Mac Chat sessions, edit `model` and `chat_task` under
`hardware_profiles.mac36` in `james/james.json`. For Muse, use
`muse-glimmer-1.5:30b` and `task_muse.json`. For Inkling, use its
exact model tag and `task_inkling.json`.

In Flow → TEST, run `flow_muse_16k_smoke.txt` followed by
`flow_muse_16k_full.txt`. Review image prompts manually as well.
The files `flow_muse_64k_recall.txt`, `flow_muse_256k_recall.txt` and
`flow_muse_1m_recall.txt` test recall of a code at the start of an archive.
Run each separately and monitor memory pressure and swap. The filename
gives the requested window. Check actual input tokens in
`results[].raw.prompt_eval_count` in `dest/model_tests/<timestamp>/report.json`.

For manual review select `flow_test_muse.txt` in Flow → TEST or
`flow_mod_muse_cz.txt` and `flow_mod_muse.txt` (English) in Flow → MODELS.
These tests switch the project to `project_test_mod` and selector to `mod`.
The `_8k` variants raise the output limit while retaining the 16K window.

### Inkling on a Mac with 32/36 GB RAM

Install the model in a terminal with
`ollama pull inkling-2-mini:26b-a5b-nvfp4`. Setup → models lists models actually
installed in Ollama; James does not maintain a fixed model list.

In Chat, select `/task task_inkling.json` to set Inkling with a 4096-token
context, 2048-token output limit, temperature 0, and seed 123. The optional
`/task task_inkling_8k.json` raises the output limit to 8192 while keeping
the context at 4096. `/mod inkling-2-mini:26b-a5b-nvfp4` changes only the model,
so it retains the current task's limits.

Flow → models includes English/Czech Inkling tests and their `_8k` variants;
Flow → test includes the targeted suite. A higher output limit improved
completion but did not fix historical errors or translation grammar. See
the [36 GB Mac evaluation (Czech)](../assistant/models/models_36g_ram2611_cz.md)
and the [Ollama model](https://ollama.com/library/inkling-2-mini:26b-a5b-nvfp4).

## Cowork

Open **Super agent 27** with w → Enter. On mac36 it uses Muse 256K, 128 steps and 40 tools. In setup-info compare requested_context, loaded_context and server_version. The log shows actual prompt tokens as input_tokens.

Use select RAG to choose a local wiki. In conversation use /rag, /rag default, /rag btc_cz or /rag off. Changing the wiki starts a fresh conversation. Chat has its own selection. The rag_search tool uses FTS5 and returns the source, page if present and chunk.

Draft confirms writes and commands even with run_confirm=false. Code follows run_confirm for commands. Super and Mac code64 provide http_get and web_fetch only for exact URLs in the current request. Browser tests use the local project server. [Czech guide](../doc_ollama_james/super_agent27_cz.md)

On `mac36`, Muse powers `code_muse` (Coding session 128, 128K). Inkling remains assigned to
`code64` (256K) and `image_prompter` (64K). The image prompter uses 16K on CPU 16 GB, 32K on CPU 32 GB and 64K on Mac 36 GB with the default models. Changing models applies `image_prompter_contexts` again (fallback 16K). Agents without a
`cowork_models` entry use the hardware profile's model, as on CPU.

The profile determines its model and available tools. Follow the displayed
session controls and review tool requests when confirmation is required.
Plans manages project plans; Activity is currently a placeholder.

Artist specializes in HTML/SVG; Musician creates Sonic Pi Ruby and MIDI files
without code validation or playback. On `mac36`, both use `qwen3.5:latest`.
Profiles select concise `.md` instructions through `system_prompt_files` in
`agent/agents.json`. Start a new agent session after editing instructions.

Cowork starts from `project.json`, independently of Chat's temporary project.
Use `set project` to select a `proj*` folder or `new/other` to enter an existing
or new folder inside the application root. This changes only the selected agent;
it does not modify `project.json`. Plans use the Code agent's project.
`select model` lists installed Ollama models; `[ tools ]` marks confirmed tool support.
`setup-info` shows the effective project, log path and database destination.

Completed runs go to James's configured `main_db` with the actual project,
task `cowork_<agent>` and agent ID. Code history also includes plan preparation.
Shared `cli_agent.json` controls `db` independently of each profile's `log`.
Failed runs are logged when enabled, but are not stored as completed DB results.
Old `cowork_code` records remain unchanged and may include other agents.

## RLPC / Laya

Open `RLPC` with `p` from the main menu:

- `Laya test`: runs `python cli_laya.py -v` on the configured input with verbose diagnostics.
- `cli_laya.json`: displays configuration, including input, questions, model folder, checkpoint and device.
- `models`: runs `python cli_laya.py -V`, showing versions and model descriptions, download status, size and revision when available. Model names are yellow.

Laya reads Markdown documents (front matter and body) and JSON questions of
types `choice`, `score` and `noul`. Checkpoints are `english`, `multilingual`
and `typed-decisions`. Install `requirements_laya.txt` into the Python environment
used to run James. Model files are separate from Ollama models; a missing model
is downloaded from Hugging Face when inference starts, requiring network access.

The supplied configuration uses `data_laya/ticket.md`, `data_laya/question.json`,
`assets/laya_models`, checkpoint `multilingual` and CPU. Relative paths resolve
from the configuration file's directory. Input/output paths follow this configuration
and CLI arguments; Cowork's temporary project does not redirect them.

```text
python cli_laya.py -V
python cli_laya.py -V -u
python cli_laya.py --batch
```

`-V` uses local metadata unless update is enabled; `-V -u` also checks Hugging Face.
Batch processing saves JSON beside each input. Flow → `RLPC_Laya` offers
`flow_laya_test1.txt`, `flow_laya_test2.txt`, `flow_laya_test3.txt` and `flow_laya_batch.txt`.
Laya's `log`, `db` and selector follow `project.json`: logs go to that project's
`log.txt`, and enabled result storage uses `data/tasks.db`, task `cli_laya.py:<questions filename>`
and model `laya:<checkpoint>`. Listing models creates no inference-result DB record.

## Flow

Flow → TEST includes flow_super27_mac_256k.txt [LONG]. This long Mac benchmark requires Muse and the btc_cz index. [Czech instructions](../proj_super27/README_cz.md)

Choose a category and flow with Up/Down, then Enter to run it.
Press `i` in a flow list to inspect the selected flow before running it.
Categories include Test, Models, Single, Code, Batch, Media, MCP, and rag_wiki.
Flows may change the active project or write outputs; check their steps.

## Database and RAG

Set web_timeout_seconds in cli_vector.json (default 20). Failed pages are listed with their URLs and reasons. Yellow indicates a completed import with warnings. [Index rebuilds](../rag_wiki/cli_vector.md)

Database lists saved tasks and answers, opens records by ID, filters them,
and supports ratings and deletion. Use Up/Down and Enter to select an action.
Monthly filters by calendar month; Last week covers today and the previous six days.

RAG manages local knowledge-base profiles and ingestion. After building a
base, select it in Chat with `/rag NAME`; `/rag off` disconnects it.

## Cowork logging

When Ollama provides timings, load_seconds measures model loading and prompt_eval_seconds measures processing of uncached input. Both values are in seconds.

Each profile in `agent/agents.json` defaults to `"log": true`. Agent events
are appended immediately to the active session project's `log.txt` as readable
plain text without terminal colours, preserving the terminal transcript.
Additional entries contain the prompt, model settings at run start or when changed,
brief step durations, errors and a final summary. Model and vision responses include
Ollama's input/output token counts and generation tokens/sec (excluding model loading
and input processing); missing metrics are marked unavailable. There are no per-fragment
diagnostic blocks. Image bytes are excluded. Set `"log": false`
in a profile and start a new session to disable it. CLI agents use `log` in
`cli_agent.json`.

## Websites in Coding and Artist sessions

Development, checks, screenshots and subsequent fixes run headless by default.
The agent opens a visible browser only at the user's explicit request, after
finishing edits and checks. Asking to build or improve a website alone does not
request a visible browser.

Example: “Build a website, check it, save browser.png and leave the finished
site open in my browser.” Coding and Artist provide `serve_project`,
`browser_test`, `browser_screenshot`, and `browser_open`. Screenshots are
saved in the active project; `inspect_image` can process them with the vision
model. Capture requires installed Edge, Chrome, or Chromium and saves one
viewport (default window 1280 × 720, configurable width/height).

The visible tab remains open when returning to the menu. The local server
ends when James exits. Browser tools accept only the active project's server
URLs returned by `serve_project`, which serves static files and does not start
Vite/Next.js. Existing run-confirmation rules apply; observe policy disallows
opening the browser and saving screenshots.

## MCP

Choose Base, Hardware, or Nostr to inspect services and their configuration.
Optional modules need their own dependencies and settings. If a module is
incomplete, James reports the missing files. Hardware and Nostr actions
follow their configured tool policies.

## Setup and more information

Select the active project and language in Setup. `cz` selects Czech Help
and About; other languages use their English versions. Chat `/lng` only
changes the current Chat session. Ollama shows the shared model settings.

- `james/james.json`: menu settings.
- `james/chat_cmd.json`: Chat defaults, accessible via Setup → james_chat.
- `james/james_flows.json`: flow lists.
- `agent/agents.json`: Cowork profiles, viewable via Setup → agents.
- Setup → tools: the complete schema-based catalog, with descriptions, required/optional parameters and tool profiles. Profile membership does not guarantee installed runtime dependencies.
- `lib/wrapp_md.json`: Markdown colours.

About gives a short project overview and library versions.
For more detail, see `james/README.md` and `james/chat_cmd.md`.
