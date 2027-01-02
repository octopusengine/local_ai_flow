# James

James is a local terminal menu for Ollama workflows.

- `Chat` runs a multi-turn conversation with a local model, project context, images, and voice input and output.
- `Cowork` provides local agent sessions for working with files, code, and tools according to the selected profile.
- `Flow` runs prepared automations from the `flows/` directory.
- `Database` browses stored tasks and answers.
- `RAG` builds and queries local knowledge bases from project sources.
- `MCP` provides access to base Model Context Protocol services and optional modules for BLE hardware and Nostr.
- `RLPC` runs Laya for structured decisions over documents and shows its local models.
- `Setup` configures the project, language, and Ollama settings.

James uses the shared client in `lib/wrapp_ollama.py`: directly in agent sessions, and through `runner.py` and `cli_ollama.py` in regular flows. Speech is handled by `cli_speech.py`, which calls the Piper library; recording transcription uses Whisper.

## Recent additions

[Muse Glimmer 1.5](../assistant/models/muse-glimmer-1.5.md) · [Inkling 2 Mini](../assistant/models/inkling-2-mini.md) · [Flow → BATCH](../flows/flow_batch_mac_muse_inkling_16k_cz.txt)

- **Super agent 27** opens first in Cowork (w → Enter). On MAC 36 GB it uses Muse Glimmer with a 256K window for documents, code, images and a selected wiki. [Czech guide](../doc_ollama_james/super_agent27_cz.md)
- **Mac profiles** — code_muse uses Muse 128K, code64 uses Inkling 256K and image_prompter uses Inkling 64K. Chat and Flow offer 1M experiments.
- **RAG** continues with available sources when a page fails and lists failed URLs and reasons at the end.

- **Muse tests** — Start with the 16K smoke test in Flow → TEST. Then check recall from long documents at 64K, 256K and 1M. Flow → MODELS includes Czech and English questions for both Muse and Inkling.
- **RLPC / Laya:** `Laya test` runs `cli_laya.py -v`; `cli_laya.json` shows its configuration; `models` shows package version, model descriptions and local download status. Checkpoints `english`, `multilingual` and `typed-decisions` have yellow headings. Laya uses its own model files and Python runtime dependencies. Prepared examples are in the Flow category `RLPC_Laya`.
- **Creative Cowork agents:** Artist works with HTML and SVG, including screenshot inspection when browser and vision support are available. Musician creates Sonic Pi Ruby and MIDI files without claiming code validation or playback. On `mac36`, both use `qwen3.5:latest`.
- **Editable instructions:** `agent/agents.json` selects concise Markdown role/skill files. Musician has standalone instructions; Artist also uses the shared coding instructions.
- **Project and history consistency:** each Cowork agent has its own temporary project selection. Logs follow that project; completed DB records identify the project and agent. `setup-info` shows the active paths.
- **Setup catalogs:** `agents` separates profiles with purple headings; `tools` lists all declared tools, parameters and profile membership directly from the schema.

See Help for dependencies, configuration and examples.

## Related library versions

```text
wrapp_ollama:   0.25.11
wrapp_log:      0.26.07
wrapp_terminal: 0.25.01
wrapp_md:       0.26.07
wrapp_system:   0.26.01
wrapp_db:       0.23.12
wrapp_mcp_server: 0.26.01
wrapp_vector:   0.1
wrapp_img:      0.26.02
wrapp_whisper:  0.26.02
wrapp_ffmpeg:   0.26.01
cli_laya:      0.1.1
```
