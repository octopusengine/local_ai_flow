# James

James je lokální terminálové menu pro pracovní postupy s Ollamou.

- `Chat` vede vícekolovou konverzaci s lokálním modelem, projektovým kontextem, obrázky a hlasovým vstupem i výstupem.
- `Cowork` nabízí lokální agentní relace pro práci se soubory, kódem a nástroji podle zvoleného profilu.
- `Flow` spouští připravené automatizace z adresáře `flows/`.
- `Database` prochází uložené úlohy a odpovědi.
- `RAG` vytváří a dotazuje lokální znalostní databáze z projektových zdrojů.
- `MCP` zpřístupňuje základní služby Model Context Protocol a volitelné moduly pro BLE hardware a Nostr.
- `RLPC` spouští Laya pro strukturované rozhodování nad dokumenty a zobrazuje její lokální modely.
- `Setup` nastavuje projekt, jazyk a Ollama volby.

James používá sdíleného klienta `lib/wrapp_ollama.py`: v agentních relacích přímo, v běžných flows přes `runner.py` a `cli_ollama.py`. Řeč zajišťuje `cli_speech.py`, který volá knihovnu Piper; přepis nahrávek používá Whisper.

## Poslední novinky

[Muse Glimmer 1.5](../assistant/models/muse-glimmer-1.5.md) · [Inkling 2 Mini](../assistant/models/inkling-2-mini.md) · [Flow → BATCH](../flows/flow_batch_mac_muse_inkling_16k_cz.txt)

- **Super agent 27** je první v Cowork (w → Enter). Na MAC 36 GB používá Muse Glimmer s oknem 256K. Pracuje s dokumenty, kódem, obrázky a vybranou wiki. [Český návod](../doc_ollama_james/super_agent27_cz.md)
- **Profily Macu** — code_muse používá Muse 128K, code64 Inkling 256K a image_prompter Inkling 64K. Okno 1M lze zkoušet v Chatu a Flow.
- **RAG** při nedostupnosti webu pokračuje s dostupnými zdroji. Na konci vypíše neúspěšné adresy a důvody.

- **Testy Muse** — Ve Flow → TEST začněte krátkým testem 16K. Pak můžete ověřit vyhledání údaje v dlouhém textu při 64K, 256K a 1M. Flow → MODELS nabízí české a anglické otázky pro Muse i Inkling.
- **RLPC / Laya:** `Laya test` spouští `cli_laya.py -v`; `cli_laya.json` zobrazí konfiguraci; `models` ukáže verzi balíčku, popisy modelů a stav lokálního stažení. Checkpointy `english`, `multilingual` a `typed-decisions` mají žluté nadpisy. Laya používá vlastní modelové soubory a Python závislosti. Připravené příklady najdete ve Flow kategorii `RLPC_Laya`.
- **Tvůrčí agenti Cowork:** Artist pracuje s HTML a SVG včetně kontroly screenshotu, pokud je dostupný prohlížeč a vision model. Musician vytváří Sonic Pi Ruby a MIDI soubory bez tvrzení o validaci kódu či přehrání. V profilu `mac36` oba používají `qwen3.5:latest`.
- **Upravitelné instrukce:** `agent/agents.json` vybírá stručné Markdown soubory s rolemi a dovednostmi. Musician má samostatné instrukce; Artist používá také společné coding instrukce.
- **Jednotný projekt a historie:** každý agent Cowork má vlastní dočasný výběr projektu. Logy patří do tohoto projektu; dokončené DB záznamy rozlišují projekt i agenta. `setup-info` ukazuje aktivní cesty.
- **Přehledy v Setup:** `agents` odděluje profily fialovými nadpisy; `tools` vypisuje všechny deklarované nástroje, parametry a přiřazení k profilům přímo ze schématu.

Závislosti, nastavení a příklady najdete v nápovědě.

## Verze souvisejících knihoven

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
