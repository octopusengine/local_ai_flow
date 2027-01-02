# Nápověda James

## Ovládání

Spusťte `python james.py` z kořene projektu se spuštěnou Ollamou.
Hlavní menu reaguje na zvýrazněnou klávesu bez Enter; `q` ukončí James.
Ve výběrových menu používejte šipky nahoru/dolů a Enter. `b` nebo mezerník
vrací z menu a stránek dokumentů zpět. V textových výzvách se řiďte
zobrazenými pokyny.

## Chat

Napište zprávu a stiskněte Enter. Pro začátek se hodí:

- `/hlp` zobrazí ovládání Chatu; `/cmd` lokalizovaný katalog příkazů pro prompty.
- `/bye` vrátí do hlavního menu; `/clr` vyčistí kontext konverzace.
- `/mod MODEL` změní model; `/lng cz` změní jazyk Chatu pro tuto relaci.
- `/bot holly` načte `bot/holly.json` a nahradí aktivní nastavení bota; zachová historii, zdroje a velikost kontextového okna. Samotné `/bot` vypíše dostupné boty. `/task TASK.json` přepne zpět na úlohu.
- Při `/bot NAME` se do kontextu přidá také úvod z `bot/NAME.md`, pokud soubor existuje a není prázdný. Chybějící Markdown se přeskočí.
- V JSON bota lze uvést `"sc": ["brief", "md"]` pro automatické short commands a `"short_commands": {"vlastni": "Instrukce"}` pro vlastní `/vlastni`. Holly obsahuje `/hlasku TÉMA`. Výstup chatu řídí Chat (`chat_reply.txt`), bot nepotřebuje `default_output_file`.
- `/add FILE` přidá projektový textový soubor; `/url URL` čitelný text webové stránky.
- `/ctx` ukáže velikost kontextu; `/src` vypíše připojené zdroje.
- `/voice` nahraje a odešle hlasový dotaz; `/say` přečte poslední odpověď.
- `/cam` pořídí snímek; `/ocr` získá jeho text; `/img` přidá popis obrázku a umožní navazující obrazový chat.
- `/rag NAME` vybere znalostní databázi; `/ask FILTER :: QUESTION` vyhledá relevantní úryvky a odešle otázku.

Zprávu lze začít zkratkou pro prompt, například `/eli5 Vysvětli gravitaci`.
Úplný seznam příkazů a argumentů pro soubory najdete pod `/hlp`.
Projektové soubory se hledají v aktivním projektu; `/proj` ukáže jeho nastavení.

[Muse Glimmer 1.5](../assistant/models/muse-glimmer-1.5.md) · [Inkling 2 Mini](../assistant/models/inkling-2-mini.md) · [Flow → BATCH](../flows/flow_batch_mac_muse_inkling_16k_cz.txt)

### Muse Glimmer na Macu

V Setup → hardware vyberte MAC 36 GB (`mac36`). V Setup → models
zkontrolujte, že Ollama nabízí `muse-glimmer-1.5:30b`.

V Chatu příkaz `/task` vypíše úlohy. Zvolená úloha nastaví model
i limity pro aktuální relaci. Příkaz `/mod` mění pouze model.

- `/task task_muse.json` nastaví kontext 16K a výstup až 2048 tokenů.
- `/task task_muse_8k.json` zachová 16K a povolí výstup až 8192 tokenů.
- Pro delší vstupy použijte `/task task_muse_64k_ctx.json`,
  `/task task_muse_256k_ctx.json` nebo `/task task_muse_1024k_ctx.json`.
  Všechny tři povolují výstup až 8192 tokenů.

Pro trvalou změnu Chatu na Macu upravte v `james/james.json` položky
`model` a `chat_task` v `hardware_profiles.mac36`. Pro Muse použijte
`muse-glimmer-1.5:30b` a `task_muse.json`. Pro Inkling zadejte jeho
přesný název a `task_inkling.json`. Nastavení platí od další relace.

Ve Flow → TEST spusťte `flow_muse_16k_smoke.txt`, pak
`flow_muse_16k_full.txt`. U obrazových promptů zkontrolujte i obsah.
Testy `flow_muse_64k_recall.txt`, `flow_muse_256k_recall.txt` a
`flow_muse_1m_recall.txt` hledají kód ze začátku archivu. Spouštějte
je jednotlivě a sledujte tlak na paměť a swap. Název udává požadované
okno. Skutečný počet vstupních tokenů najdete v `results[].raw.prompt_eval_count`
v souboru `dest/model_tests/<čas>/report.json`.

Pro ruční hodnocení vyberte ve Flow → TEST `flow_test_muse.txt`
nebo ve Flow → MODELS `flow_mod_muse_cz.txt` či `flow_mod_muse.txt` (EN).
Tyto testy přepnou projekt na `project_test_mod` a selektor na `mod`.
Varianty `_8k` zvýší výstupní limit při stejném kontextu 16K.

### Inkling na Macu s 32/36 GB RAM

Model nainstalujte v terminálu příkazem
`ollama pull inkling-2-mini:26b-a5b-nvfp4`. Setup → models vypisuje skutečně
nainstalované modely z Ollamy; nejde o pevný seznam v James.

V Chatu vyberte `/task task_inkling.json`: nastaví model Inkling, kontext 4096,
výstupní limit 2048, teplotu 0 a seed 123. Volitelný
`/task task_inkling_8k.json` zvýší výstupní limit na 8192; kontext zůstává 4096.
Samotné `/mod inkling-2-mini:26b-a5b-nvfp4` mění pouze model, nikoli limity úlohy.

Flow → models nabízí EN/CZ testy Inklingu včetně variant `_8k`; Flow → test
obsahuje cílenou sadu. Vyšší limit zlepšil úplnost odpovědí, ale neopravil
historické chyby ani jazykové nedostatky překladu. Viz
[vyhodnocení na 36GB Macu](../assistant/models/models_36g_ram2611_cz.md) a
[model v Ollamě](https://ollama.com/library/inkling-2-mini:26b-a5b-nvfp4).

## Cowork

**Super agent 27** otevřete z hlavní nabídky přes w → Enter. Na mac36 má Muse 256K, 128 kroků a 40 nástrojů. V setup-info porovnejte požadované okno (requested_context) s načteným oknem (loaded_context) a verzí serveru (server_version). Počet tokenů ve zprávě ukazuje log jako input_tokens.

V select RAG vyberte lokální wiki. V konverzaci funguje /rag, /rag default, /rag btc_cz a /rag off. Změna wiki zahájí novou konverzaci. Chat si drží vlastní výběr. Nástroj rag_search vyhledává přes FTS5 a vrací soubor, případnou stránku a úsek.

Režim draft vyžaduje potvrzení zápisů a příkazů i při run_confirm=false. V code se příkazy řídí run_confirm. Super a na Macu také code64 nabízejí http_get a web_fetch pouze pro přesné URL z aktuální zprávy. Lokální test prohlížeče používá server projektu. [Podrobný návod](../doc_ollama_james/super_agent27_cz.md)

V profilu `mac36` nabízí Muse agenta `code_muse` (Coding session 128, 128K).
Agent image prompter s výchozími modely používá 16K na CPU 16 GB, 32K na CPU 32 GB a 64K na Macu 36 GB. Při změně modelu se kontext znovu nastaví podle `image_prompter_contexts` (jinak 16K).
Inkling zůstává u `code64` (256K) a `image_prompter` (64K).
Mapování určuje `cowork_models`. Bez přiřazení se použije model
hardwarového profilu, například na CPU.

Profil určuje model a dostupné nástroje. Řiďte se zobrazeným ovládáním relace
a posuzujte požadavky nástrojů, které vyžadují potvrzení.
Plans spravuje projektové plány; Activity je zatím pouze připravená položka.

Artist se specializuje na HTML/SVG; Musician vytváří Sonic Pi Ruby a MIDI
bez validace kódu či přehrávání. V profilu `mac36` oba používají `qwen3.5:latest`.
Profily vybírají stručné `.md` instrukce přes `system_prompt_files` v
`agent/agents.json`. Po změně instrukcí spusťte novou agentní relaci.

V nabídce agenta `set project` vyberete šipkami a Enterem adresář `proj*`
z kořenového adresáře aplikace. První položka `new/other` umožní zadat
libovolný adresář uvnitř kořene aplikace, i bez prefixu `proj`: existující
použije, neexistující vytvoří a nastaví. `select model` stejným způsobem vybírá
z nainstalovaných modelů Ollamy. `b` nebo mezerník se vrací beze změny.
Cowork začíná projektem z `project.json`, nezávisle na dočasném projektu Chatu.
Volby platí pouze pro vybraného agenta a nepřepisují `project.json`; ostatní
agenti si drží vlastní nastavení. Plans používá projekt agenta Code.
`setup-info` ukáže skutečný projekt, cestu k logu a cílovou databázi.
U modelů se ověřují schopnosti z Ollamy. Pouze modely s ověřenou podporou
nástrojů mají označení `[ tools ]`; ostatní jsou bez štítku.

Dokončené běhy se ukládají do Jamesem nastavené `main_db` se skutečným projektem,
úlohou `cowork_<agent>` a ID agenta. Historie Code zahrnuje také přípravu plánu.
Sdílený přepínač `db` v `cli_agent.json` je nezávislý na `log` jednotlivých profilů.
Chybové běhy se při zapnutém logování zapíší do logu, nikoli jako dokončené DB výsledky.
Starší záznamy `cowork_code` zůstávají beze změny a mohou zahrnovat jiné agenty.

## Logování Cowork

Pokud Ollama pošle měření, log uvádí load_seconds pro načtení modelu a prompt_eval_seconds pro zpracování nové části vstupu. Oba časy jsou v sekundách.

Každý profil v `agent/agents.json` má výchozí `"log": true`. Agent průběžně
připojuje čitelný text bez terminálových barev do `log.txt` v pracovním adresáři
aktivní relace. Zachovává se průběžný přepis terminálu. Navíc se stručně zapisuje
zadání, nastavení modelu na začátku běhu nebo při změně, časy kroků, chyby
a závěrečný souhrn. U odpovědí včetně vision jsou počty vstupních a výstupních
tokenů a rychlost generování tokenů/s podle metrik Ollamy; chybějící údaje jsou
označené unavailable. Rychlost nezahrnuje načítání modelu ani zpracování vstupu.
Jednotlivé fragmenty nemají vlastní diagnostické bloky. Obrázková data se nelogují.
Pro vypnutí nastavte u příslušného profilu `"log": false` a spusťte novou relaci.
CLI agent používá přepínač `log` v `cli_agent.json`.

## RLPC / Laya

V hlavním menu otevřete `RLPC` klávesou `p`:

- `Laya test`: spustí `python cli_laya.py -v` nad nastaveným vstupem s podrobnou diagnostikou.
- `cli_laya.json`: zobrazí konfiguraci vstupu, otázek, adresáře modelů, checkpointu a zařízení.
- `models`: spustí `python cli_laya.py -V`; ukáže verze, popisy modelů a stav stažení, případně velikost a revizi. Jména modelů jsou žlutá.

Laya čte Markdown dokumenty (front matter a tělo) a JSON otázky typu `choice`,
`score` a `noul`. Nabízí checkpointy `english`, `multilingual` a `typed-decisions`.
Závislosti z `requirements_laya.txt` nainstalujte do Python prostředí, kterým
spouštíte James. Modelové soubory jsou samostatné vůči Ollamě; chybějící model
se při spuštění inference stáhne z Hugging Face, což vyžaduje přístup k síti.

Dodaná konfigurace používá `data_laya/ticket.md`, `data_laya/question.json`,
`assets/laya_models`, checkpoint `multilingual` a CPU. Relativní cesty se řeší
vůči adresáři konfiguračního souboru. Vstupy a výstupy řídí tato konfigurace
a CLI argumenty; dočasný projekt Cowork je nepřesměruje.

```text
python cli_laya.py -V
python cli_laya.py -V -u
python cli_laya.py --batch
```

`-V` používá lokální údaje, pokud není zapnutá aktualizace; `-V -u` ověří také
Hugging Face. Dávkové zpracování ukládá JSON vedle každého vstupu. Flow → `RLPC_Laya`
nabízí `flow_laya_test1.txt`, `flow_laya_test2.txt`, `flow_laya_test3.txt` a `flow_laya_batch.txt`.
Přepínače Laya `log`, `db` a selector se řídí `project.json`: log patří do
`log.txt` tohoto projektu, zapnuté ukládání výsledků do `data/tasks.db` používá
úlohu `cli_laya.py:<soubor otázek>` a model `laya:<checkpoint>`.
Samotný výpis modelů nevytváří DB záznam výsledku inference.

## Flow

Ve Flow → TEST položka flow_super27_mac_256k.txt [LONG] spustí dlouhé měření na Macu. Vyžaduje Muse a index btc_cz. [Postup](../proj_super27/README_cz.md)

Šipkami vyberte kategorii a flow, Enter jej spustí.
Klávesa `i` v seznamu zobrazí obsah vybraného flow před spuštěním.
Kategorie zahrnují Test, Models, Single, Code, Batch, Media, MCP a rag_wiki.
Flows mohou měnit aktivní projekt nebo zapisovat výstupy; zkontrolujte jejich kroky.

## Database a RAG

V cli_vector.json nastavte web_timeout_seconds (výchozí 20). Při nedostupnosti stránky se vypíše URL a důvod. Žluté varování znamená dokončený import s výpadky. [Obnova indexu](../rag_wiki/cli_vector_cz.md)

Database vypisuje uložené úlohy a odpovědi, otevírá záznamy podle ID,
filtruje je a umožňuje hodnocení i mazání. Akci vyberte šipkami a Enter.
Monthly filtruje kalendářní měsíc; Last week zahrnuje dnešek a šest předchozích dní.

RAG spravuje profily lokálních znalostních databází a načítání zdrojů.
Vytvořenou databázi připojte v Chatu pomocí `/rag NAME`; `/rag off` ji odpojí.

## Web v relacích Coding a Artist

Vývoj, kontroly, screenshoty i následné úpravy probíhají standardně skrytě.
Viditelný prohlížeč agent otevře pouze na výslovnou žádost uživatele,
po dokončení úprav a kontrol. Samotné zadání vytvořit nebo vylepšit web
viditelný prohlížeč nevyžaduje.

Například: „Vytvoř web, zkontroluj ho, ulož browser.png a hotový web nech
otevřený v prohlížeči.“ Profily Coding a Artist mají nástroje `serve_project`,
`browser_test`, `browser_screenshot` a `browser_open`. Screenshot se ukládá
do aktivního projektu; `inspect_image` ho může zpracovat pomocí vision modelu.
Snímání potřebuje nainstalovaný Edge, Chrome nebo Chromium a zachycuje jeden
výřez stránky (výchozí okno 1280 × 720, nastavitelné width/height).

Viditelná karta zůstane otevřená i po návratu z Coding session do menu.
Lokální server běží jen do ukončení Jamese. Nástroje přijímají pouze URL
serveru aktivního projektu spuštěného přes `serve_project`; ten obsluhuje
statické soubory, nespouští Vite/Next.js. Platí nastavená pravidla potvrzování
spouštění; režim observe otevření prohlížeče ani zápis screenshotu nepovoluje.

## MCP

Vyberte Base, Hardware nebo Nostr pro přehled služeb a jejich konfigurace.
Volitelné moduly potřebují vlastní závislosti a nastavení. U neúplného modulu
James vypíše chybějící soubory. Akce hardwaru a Nostr se řídí nastavenými
pravidly nástrojů.

## Setup a další informace

V Setup vyberte aktivní projekt a jazyk. `cz` zvolí českou nápovědu a About;
ostatní jazyky používají anglické verze. Chatový `/lng` mění jen aktuální
relaci Chatu. Ollama zobrazí společná nastavení modelů.

- `james/james.json`: nastavení menu.
- `james/chat_cmd.json`: výchozí nastavení Chatu, dostupné přes Setup → james_chat.
- `james/james_flows.json`: seznamy flows.
- `agent/agents.json`: profily Cowork, dostupné přes Setup → agents.
- Setup → tools: úplný přehled ze schématu, s popisy, povinnými/volitelnými parametry a profily nástrojů. Zařazení do profilu samo nezaručuje nainstalované závislosti.
- `lib/wrapp_md.json`: barvy Markdownu.

About obsahuje stručné představení projektu a verze knihoven.
Podrobnosti najdete v `james/README.md` a `james/chat_cmd.md`.
