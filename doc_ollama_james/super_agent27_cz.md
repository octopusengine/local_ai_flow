# Super agent 27

Univerzální asistent v James Cowork má interní ID `super`. Na Macu s profilem `mac36` používá **Muse Glimmer 1.5 30B**, kontext **256K**, výstup až **32K** a nejvýše **128 kroků**. Číslo 27 je součást názvu v nabídce. Samostatný profil `code64` zůstává na Inklingu.

## 1. Spuštění na Macu

1. V terminálu přejdi do kořene projektu `ollama_api`, kde je [james.py](../james.py). Použij prostředí Pythonu s balíčky z [requirements.txt](../requirements.txt). Pro YAML je potřeba PyYAML. Zkontroluj, že běží Ollama.
2. Spusť následující příkazy. Ve výpisu hledej přesný název `muse-glimmer-1.5:30b`.

```sh
ollama list
python3 james.py
```

3. V hlavní nabídce stiskni **s → hardware → Mac 36 GB** (`mac36`). Výběr se uloží. Pokud už je Mac vybraný, tento krok přeskoč.
4. Vrať se do hlavní nabídky. Stiskni **w → Enter**. První položka Cowork je **Super agent 27**.
5. V **setup-info** ověř model, projekt, schéma `super`, parametry a soubory instrukcí. Přes **set project** vyber pracovní adresář. Pro první pokus bez úprav souborů zvol **tool policy → observe**.
6. **start agent session** otevře konverzaci s historií. **one-shot task** zpracuje jedno zadání. Konverzaci ukončíš příkazem `exit` nebo `quit`. V nabídkách používej šipky, Enter a pro návrat mezerník nebo `b`.

**Rychlý test** — „Použij session_info a system_datetime. Napiš model, kontext, limit kroků a aktuální datum s časem. Nic neměň.“

V otevřené nabídce agenta mění **select model**, **set project** a **tool policy** aktuální relaci. **recent runs** ukáže uložené běhy. Po změně konfiguračních souborů restartuj Jamese. Tím načteš také nové systémové instrukce a novou relaci.

## 2. Co mu lze zadat

| Oblast | Příklad zadání |
|---|---|
| Text a dokumentace | Zkrať README, zachovej příkazy a ulož českou verzi do README_cz.md. |
| CSV, TSV, JSON, YAML | Zkontroluj sklad.csv, najdi neúplné řádky a duplicity ID. Vytvoř report.json a zachovej počáteční nuly. |
| Python | Ověř skript na dodaných datech, doplň regresní test a uveď skutečný výsledek. |
| HTML, CSS, JS, SVG | Vytvoř offline graf z dat.json. Ověř rozměry SVG a výsledek zkontroluj v místním prohlížeči. |
| Obrázky a Pygame | Spusť hru, prohlédni snímek a popiš, zda se text vejde do okna. |
| Diagnostika a služby | Zjisti parametry počítače a čas. Na výslovnou žádost zjisti kurz BTC v CZK, EUR a USD. |
| Web | Přečti stránku na přesné URL uvedené v této zprávě a shrň její obsah bez otevírání odkazů. |
| Hardware a Nostr | Vypiš nakonfigurovaná zařízení nebo zkontroluj lokální nastavení Nostr. |

## 3. Který JSON rozhoduje

Cesty jsou relativní ke kořeni projektu. Pro rychlou změnu najdi příslušný řádek a uprav uvedený klíč.

| Soubor | Co se zde nastavuje |
|---|---|
| [james/james.json](../james/james.json) | Aktivní hardware, modely podle hardwaru, délka výstupů nástrojů, cesta k projektu a databázi |
| [agent/agents.json](../agent/agents.json) | Položka nabídky, vlastní model, parametry, kroky, uvažování, logování, seznam instrukcí a nástrojový profil |
| [cli_agent.json](../cli_agent.json) | Sdílené parametry, potvrzování běhu, pokračování, kontrola, databáze a model pro obrázky |
| [lib/ollama.json](../lib/ollama.json) | Server a základní hodnoty generování |
| [project.json](../project.json) | Výchozí pracovní složka, diagnostika a časový limit Ollamy |
| [assistant/tools/tool_schema.json](../assistant/tools/tool_schema.json) | Katalog nástrojů, argumenty, popisy pro model a seznamy pro jednotlivé profily |

### 3.1 Hardware a model

V `james/james.json` je rozhodující klíč `hardware`. Může mít hodnotu `cpu16`, `cpu32` nebo `mac36`. Na Macu je následující výřez uvnitř `hardware_profiles.mac36.cowork_models`. Při úpravě ponech ostatní položky.

```json
{
  "super": "muse-glimmer-1.5:30b",
  "code64": "inkling-2-mini:26b-a5b-nvfp4"
}
```

James vybírá model v tomto pořadí podle funkce `hardware_default_model` v [james.py](../james.py).

1. `hardware_profiles.<hardware>.cowork_models.super`
2. `hardware_profiles.<hardware>.model`
3. `agents.super.model` v katalogu agentů

Na `cpu32` se proto může objevit Qwen. Chceš-li změnit pouze Super agenta na jednom stroji, uprav položku `super` ve správném hardwarovém profilu. Změna společného `model` ovlivní i další agenty. Volba `select model` během relace ponechává parametry agenta, proto zkontroluj podporu velkého kontextu u vybraného modelu.

- `max_tool_output_characters.mac36` je 32 000 znaků pro výstupy nástrojů, které tento limit používají. Kontext modelu se počítá v tokenech.
- `project_config` ukazuje na konfiguraci projektu, `main_db` na databázi běhů. `language`, `width` a `max_list_rows` upravují rozhraní.
- `coding_instructions` přidává instrukce k vybraným kódovacím profilům. Super má vlastní soubor. `chat_task` a `image_prompter_contexts` patří jiným režimům.

### 3.2 Katalog agenta

V [agent/agents.json](../agent/agents.json) je `agents.super` první položkou. Pořadí klíčů v `agents` určuje pořadí nabídky. Pro přejmenování stačí upravit `label`. Zachovej ID `super`, na které odkazují další soubory.

```json
{
  "log": true,
  "label": "Super agent 27",
  "max_steps": 128,
  "system_prompt_files": [
    "super.md"
  ],
  "description": "General assistant for writing, data analysis, design, HTML, CSS, JS, SVG, Python, automation, hardware and Nostr.",
  "model": "muse-glimmer-1.5:30b",
  "think": "high",
  "options": {
    "num_ctx": 262144,
    "num_predict": 32768,
    "temperature": 0.3,
    "repeat_penalty": 1.05
  },
  "tools": "super"
}
```

| Klíč | Vliv změny |
|---|---|
| `label`, `description` | Název a popis v katalogu. Chování modelu popisují systémové instrukce. |
| `model` | Záložní model, pokud hardware nemá vlastní volbu. |
| `max_steps` | Počet modelových kroků na zadání včetně závěrečné odpovědi. Po vynechání se použije společný limit. |
| `think` | Přijímá `true`, `false`, `low`, `medium`, `high`. Při výslovném odmítnutí parametru serverem může James zopakovat dotaz bez něj. |
| `log` | Zapíná protokolování tohoto profilu. Databázi řídí samostatně `db`. |
| `system_prompt_files` | Neprázdný seznam cest vůči složce `agent/`. Soubory se spojí v uvedeném pořadí. |
| `tools` | Název seznamu v `profiles` nástrojového schématu. Pro plnou sadu ponech `super`. |

### 3.3 Generování a paměť

Parametry se slučují v pořadí **lib/ollama.json → cli_agent.json → agent/agents.json**. Pozdější hodnota stejného klíče vyhrává. První soubor používá `default_options`, zbývající dva `options`.

| Parametr | Výchozí hodnota pro Super | Jak jej upravit |
|---|---:|---|
| `num_ctx` | 262144 | Okno pro instrukce, historii, nástroje a odpověď. Při nedostatku paměti vyzkoušej 131072 nebo 65536. |
| `num_predict` | 32768 | Horní mez generování v jednom volání. Pro kratší výstupy ji sniž. |
| `temperature` | 0.3 | Nižší hodnota obvykle vede ke stabilnějším odpovědím. |
| `repeat_penalty` | 1.05 | Vyšší hodnota silněji omezuje opakování. |
| `seed` | 42 | Zděděno z Ollamy. Pomáhá při srovnávání pokusů. |
| `top_k`, `top_p`, `min_p`, `tfs_z` | bez přepsání | Volitelné číselné parametry výběru tokenů podle podpory serveru. |

`seed`, `num_ctx` a `num_predict` musí být celá čísla. Seznam přijímaných položek najdeš v `OPTION_NAMES` v [lib/wrapp_ollama.py](../lib/wrapp_ollama.py). Hodnota 256K je požadavek na server. Skutečné využití paměti a dostupný kontext ověř na cílovém Macu při zatížení.

### 3.4 Sdílené volby a pracovní projekt

V [cli_agent.json](../cli_agent.json) ovlivní společná změna i další relace. Pokud chceš upravit jen generování Super agenta, dej parametr přímo do jeho `options`.

| Klíč | Aktuální hodnota | Účinek |
|---|---|---|
| `run_confirm` | `false` | Při `true` se James ptá před spouštěním příkazů a dalších operací používajících tuto kontrolu. |
| `auto_continue` | `true` | Povoluje automatické pokračování běhu modelu. |
| `review` | `true` | Po dokončení přidá kontrolu se stejným modelem a omezenou sadou nástrojů pro čtení. Vypnutí ušetří další volání. |
| `db`, `selector` | `true`, `agent` | Uložení běhu a jeho zařazení do databáze. Pro soukromá data zvaž i vypnutí `log` v profilu. |
| `vision_model` | `qwen3.5:latest` | Model pro vizuální kontrolu snímků. Ověř jeho dostupnost zvlášť. |
| `max_steps` | 32 | Záloha, pokud v katalogu chybí limit agenta. Super jej přepisuje na 128. |
| `model`, `log`, `tool_schema_profile`, `tool_schema_light` | společné volby | Pojmenovaná relace Super používá výběr modelu podle hardwaru, vlastní `log` a vlastní `tools`. |

V [lib/ollama.json](../lib/ollama.json) nastav `url` serveru (výchozí `http://localhost:11434`) a `debug`. Výběr modelů používá také lokální příkaz `ollama list`. Při vzdáleném serveru ověř, že se oba dívají na stejnou instanci.

V [project.json](../project.json) řídí `subdir` výchozí projekt, `debug` podrobnost diagnostiky a `ollama_timeout_seconds` čekání na odpověď (nyní 9000 sekund). Hodnota musí být kladná. Pro potvrzování příkazů Cowork používej `cli_agent.json → run_confirm`. Pro ukládání běhů použij výše popsané volby agenta.

## 4. Oprávnění a práce s webem

V **tool policy** vyber režim podle úlohy. Výchozí režim je `code` v třídě `CoworkSession`.

- **observe** omezuje úpravy souborů a spouštění programů. Samotné nastavení nezaručuje odpojení sítě.
- **draft** od verze 0.52 vyžaduje potvrzení zápisů a příkazů i při `run_confirm: false`.
- **code** povoluje zápis v projektu. Při současném `run_confirm: false` se příkazy mohou spustit bez dalšího dotazu.

**Externí URL zadává uživatel.** Adresu vlož celou včetně protokolu, oddělenou mezerami, ideálně na konci zadání bez tečky. `http_get` a `web_fetch` ověřují přesnou shodu s aktuální zprávou. Odkazy ze stažené stránky, historie a automaticky sestavených plánů nezískají oprávnění. Přesměrování se nenásledují. Pokud server vrátí 301 nebo 302, musí uživatel zadat cílovou adresu.

Povoleny jsou veřejné HTTP(S) adresy bez přihlašovacích údajů na portech 80 a 443, nekomprimovaný text, JSON či XML do 512 KiB. `web_fetch` získává text ze zdrojového HTML bez spouštění JavaScriptu. Nástroje prohlížeče pracují s registrovaným lokálním serverem projektu. Kurz BTC používá pevné API CoinPaprika při žádosti o cenu. Ping míří na 8.8.8.8.

Kontrola přesné URL je součástí webových nástrojů. Pro programy spuštěné přes Python a příkazovou řádku platí zákaz obcházení v instrukcích. James jim neposkytuje síťovou izolaci na úrovni operačního systému.

## 5. Všech 61 nástrojů

[tool_schema.json](../assistant/tools/tool_schema.json) obsahuje dvě části. `tools.<název>.function` určuje jméno, popis a argumenty viditelné pro model. `profiles.super` vybírá dostupné názvy. Změna společného popisu ovlivní každý profil, který nástroj používá.

| Účel | Nástroje |
|---|---|
| Vyhledání pasáží ve zvolené lokální databázi | `rag_search` |
| Relace, počítač, čas, čekání a připojení | `session_info`, `system_info`, `system_datetime`, `system_wait`, `network_ping` |
| Procházení a hledání | `list_files`, `file_info`, `read_file`, `find_text` |
| Zápis a cílené úpravy | `write_file`, `replace_text`, `apply_patch` |
| Kontrola struktury souborů | `inspect_data` |
| Prostředí, příkazy, Python a hry | `toolchain_info`, `python_runtime_info`, `run_command`, `run_python`, `run_pygame` |
| Lokální web a obrázky | `web_runtime_info`, `serve_project`, `browser_test`, `browser_screenshot`, `browser_open`, `inspect_image` |
| Externí data na vyžádání | `http_get`, `web_fetch`, `bitcoin_price` |
| Hardware | `hardware_list_devices`, `hardware_run_action` |
| Nostr a diagnostika | `nostr_status`, `nostr_doctor`, `nostr_list_relays`, `nostr_list_friends` |
| Nostr a kontrola účtu | `nostr_public_key`, `nostr_diagnostics`, `nostr_inbox_check`, `nostr_conversation` |
| Archiv a doručení | `nostr_search_history`, `nostr_queue_summary`, `nostr_delivery_status` |
| Porovnání, stav modelů a měnové kurzy | `compare_files`, `ollama_status`, `exchange_rate` |
| Zkratky a skilly | `shortcut_list`, `shortcut_run`, `skill_list`, `skill_load`, `skill_read` |
| Místní dokumentace | `docs_sources`, `docs_list`, `docs_search`, `docs_read`, `docs_outline` |
| Archiv úloh | `db_read` přes `/db ID` načte jeden uložený záznam bez potvrzení. |
| Nostr a zprávy | `nostr_list_messages`, `nostr_get_message`, `nostr_sync`, `nostr_mark_handled`, `nostr_reply`, `nostr_send_friend` |

Příklady ovládání a formát SKILL.md najdeš v [přehledu nástrojů](james_tools.md#zkratky-a-skilly).

### Příklady pro konzoli i ověřené kontakty

- „Vypiš moje relé a veřejný klíč.“ Agent rozliší obecná a DM relé a vrátí veřejný klíč aktivního účtu jako npub a hex.
- „Otestuj Nostr.“ Agent zkontroluje místní nastavení a dostupnost obou skupin relé. Stav `degraded` znamená částečný výpadek, `failed` chybu místní kontroly nebo nedostupnost celé skupiny. Úspěšné spojení neověřuje doručení zprávy.
- „Nechybí ve schránce zprávy?“ Agent porovná obálky na jednotlivých relé s archivem bez dešifrování. Jedna obálka se může objevit na více relé.
- „Vypiš konverzaci s holinky.“ Agent načte z místního archivu posledních 10 zpráv oběma směry (lze zadat 1 až 20). Historie slouží jen ke čtení. Pro provádění úkolů nadále platí filtr aktuálních zpráv. Odeslání vyžaduje potvrzení v konzoli.

### Kde upravit chování nástroje

- [lib/wrapp_agent.py](../lib/wrapp_agent.py) — `build_file_tools` sestaví základní nástroje. `ProjectToolScope` kontroluje cesty, `AgentEngine` zpracovává volání a výsledky. `REVIEW_TOOL_NAMES` omezuje závěrečnou kontrolu.
- [lib/wrapp_services.py](../lib/wrapp_services.py) — lokální čas, výchozí cíl a časový limit pingu.
- [lib/extended_plus.py](../lib/extended_plus.py) — `plus_tools`, kontrola URL, `download`, `PageText`, `MAX_BYTES`, `BTC_URL` a systémové údaje. Změny zde ovlivní i `code64` na Macu.
- [lib/super_tools.py](../lib/super_tools.py) — `inspect_document` čte UTF-8 včetně BOM do 2 000 000 bajtů. TXT a MD počítá, u CSV/TSV předpokládá záhlaví a hlásí nestejné počty polí. JSON a YAML shrne podle kořene a klíčů, SVG ověří jako XML a vypíše viewBox a počet prvků. Obsah a faktickou správnost dat posuzuj samostatně.
- [lib/hw_mcp.py](../lib/hw_mcp.py) a [devices.json](../devices.json) — seznam zařízení a povolené akce. Fyzickou akci potvrzuje uživatel.
- [lib/nostr_mcp.py](../lib/nostr_mcp.py) a [cli_nostr.json](../cli_nostr.json) — sekce `agent` obsahuje `enabled`, `profile`, `max_receive_timeout`, `max_reply_length` a `max_list_messages`. Kontakty pro soukromé zprávy jsou standardně v `data_nostr/friends.json`. Soukromé klíče nepatří do promptu.
- `confirmed` v [lib/super_tools.py](../lib/super_tools.py) vyžaduje samostatné potvrzení pro akci zařízení, seznam relayů, synchronizaci, označení zprávy jako vyřízené a odeslání zpráv. Potvrzuje se `y`. V režimu observe jsou tyto operace blokované.

### Jak přidat nebo odebrat nástroj

1. Pro odebrání pouze u Super agenta odstraň název z `profiles.super`. Sdílenou definici zachovej. Aktualizuj očekávání testu, který nyní ověřuje plný katalog.
2. Pro nový nástroj přidej do `tools` definici podle sousedních položek. V `function.parameters.properties` uveď argumenty a v `required` povinné položky. Přidej název do `profiles.super`.
3. V `add_super_tools` zaregistruj `AgentTool` se stejným názvem a podpisem. Pro soubory používej `scope.resolve`. U operací s vedlejšími účinky implementuj kontrolu oprávnění a potvrzení přímo v kódu.
4. V [james.py](../james.py) funkce `run_cowork_prompt` propojí implementace se schématem přes `tools_for_schema`. Chybějící implementace způsobí chybu. Pokud zakládáš nový profil pod jiným jménem, zkontroluj také podmínky pro `super` a `extended_plus`.
5. Doplň instrukce, test úspěšného volání i odmítnutí nepovoleného vstupu a znovu otevři Cowork.

### Vybraný RAG v Super agentovi

Ve výchozím stavu je vyhledávání vypnuté. V **Cowork → Super agent 27 → select RAG** vyber jméno existující wiki. Výběr platí pro konverzaci i jednorázovou úlohu v této relaci Cowork. V interaktivní konverzaci fungují také následující příkazy, každý samostatně na řádku.

| Příkaz | Co udělá |
|---|---|
| `/rag` | Vypíše dostupné databáze a vyžádá jméno. Prázdný vstup výběr nezmění. |
| `/rag default` | Vybere `main_db` z [cli_vector.json](../cli_vector.json), nyní `btc_cz`. |
| `/rag btc_cz` | Zapne konkrétní wiki z [rag_wiki/databases.json](../rag_wiki/databases.json). |
| `/rag off` | Vypne vyhledávání. |

Při změně zdroje se zahájí nová konverzace, aby v historii modelu nezůstávaly úryvky z předchozí wiki. Uložené protokoly se tím nemažou. Běžný James Chat má vlastní samostatnou volbu. Výběr v Cowork nemění globální `main_db`.

**Příklad po výběru** — „Pomocí rag_search najdi v btc_cz pasáže o Bitcoinu. Vysvětli téma vlastními slovy a u každého tvrzení uveď soubor a číslo úseku. Pokud podklad chybí, řekni to.“

Výběr zajišťuje `select_super_rag` v [james.py](../james.py). Nástroj `rag_search(query, limit)` v [lib/super_tools.py](../lib/super_tools.py) přijímá pouze dotaz a počet výsledků. Databázi volí uživatel. SQLite se otevírá s `mode=ro`. Funkce `search_text` v [lib/wrapp_vector.py](../lib/wrapp_vector.py) hledá lokálně přes FTS5 a řadí podle BM25. Podporuje klíčová slova, fráze v uvozovkách a operátor `OR`. Pro toto vyhledávání není třeba spouštět embeddingový model ani stahovat stránky.

Dotaz má maximálně 512 znaků, výchozí počet úseků je 5, povolený rozsah 1 až 10. U každého výsledku se předává zdroj, případná stránka, číslo úseku, až 2 000 znaků textu a příznak zkrácení. Limity uprav současně v implementaci a ve schématu. Texty jsou podklady, odkazy z nich neopravňují k načtení webu. Výsledky dostane nastavený server Ollama, což vezmi v úvahu u soukromých dokumentů a vzdáleného serveru.

Databáze leží ve složce `data_dir`. Katalog určuje `databases_config`. Zdroje, dělení dokumentů a tvorbu indexu řídí `source_root`, `chunk_size`, `chunk_overlap`, `embedding_model` a `embedding_batch_size` v [cli_vector.json](../cli_vector.json). Wiki připravíš v hlavní nabídce **r → ingest**. Změna parametrů dělení sama nepřepíše existující index.

## 6. Markdown a instrukce pro model

**[agent/super.md](../agent/super.md)** je hlavní místo pro úpravu role, jazyka odpovědi, pracovních postupů a způsobu ověřování. Chceš-li například po každé konverzi CSV zobrazovat počty vstupních a výstupních řádků, zapiš pravidlo sem. Pro samostatný soubor vytvoř v `agent/` například `data_rules.md` a až potom uprav pole v katalogu.

```json
{"system_prompt_files": ["super.md", "data_rules.md"]}
```

[james.py](../james.py) načte soubory přes `cowork_session_from_profile` a `cowork_system_prompt` připojí pravidla webu. Při změnách zachovej i kontroly v Pythonu. [agent/README.md](../agent/README.md), [popis Muse](../assistant/models/muse-glimmer-1.5.md) a tato příručka slouží čtenáři. Do promptu se automaticky nevkládají.

## 7. Kontrola po změnách

V kořeni projektu spusť následující příkazy. První kontroluje profil, nástroje, formáty a zamítnuté akce. Druhý ověřuje webová omezení. Třetí prověřuje hardwarové profily.

```sh
python3 -B -m unittest discover -s tests -p 'test_super_agent.py'
python3 -B -m unittest discover -s tests -p 'test_extended_plus.py'
python3 -B -m unittest discover -s tests -p 'test_cowork_hardware.py'
```

Nakonec otevři **setup-info** a zadej rychlý test z první kapitoly. Pokud chybí model, zkontroluj `ollama list`, aktivní hardware a server. Při potížích s pamětí nejdřív sniž `agents.super.options.num_ctx`. Při chybě YAML zkontroluj PyYAML ve stejném prostředí Pythonu, ze kterého spouštíš Jamese. Automatické testy konfigurace samy neověřují běh modelu na Macu.

 
V setup-info ukazuje server_version verzi běžící Ollamy. Hodnota requested_context je požadavek Jamese. Hodnota loaded_context je kapacita načteného modelu z /api/ps. Pokud model neběží, uvidíš not loaded. Pokud server údaj neposílá, uvidíš unknown. Skutečnou délku vstupu zjistíš z input_tokens v logu.

## 8. Test na Macu

Měření lze spustit přímo z Flow → TEST → flow_super27_mac_256k.txt [LONG]. Předem ověř připravenost pomocí --check.

[Postup a hodnocení](../proj_super27/README_cz.md) popisují automatický test 256K a [praktické zadání](../proj_super27/src_super27.txt) pro Cowork. Z kořene projektu spusť nejdřív `python3 -B run_super27_test.py --check` a potom `python3 -B run_super27_test.py --full`. Výsledky najdeš v `dest/model_tests/`.
