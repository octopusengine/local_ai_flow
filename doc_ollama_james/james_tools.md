# Jam3$ – nástroje Super agenta 27

Přehled obsahuje **61 dostupných nástrojů**. Čísla slouží k orientaci v dokumentu. Přesné názvy a parametry určuje profil `super` v [katalogu nástrojů](../assistant/tools/tool_schema.json).

Ověřený kontakt z `friends.json` může používat Nostr jako vzdálenou konzoli. Super agent provádí povolené akce zařízení a posílá zprávy ověřeným kontaktům bez dotazu v terminálu. Platí to pro všechny kontakty na whitelistu. Režim `observe` tyto akce dál blokuje.

## Dostupné nástroje

### Relace, systém a čas

| Č. | Nástroj | Co umí |
|---:|---|---|
| 1 | `session_info` | Zobrazí aktivní model, projekt, pravidla relace a využití limitu kroků. |
| 2 | `system_info` | Zjistí operační systém, procesor, velikost RAM a volné místo na disku projektu. |
| 3 | `system_datetime` | Vrátí místní datum a čas včetně posunu vůči UTC. |
| 4 | `system_wait` | Počká zadaný počet sekund před dalším krokem. |

### Soubory a úpravy projektu

| Č. | Nástroj | Co umí |
|---:|---|---|
| 5 | `list_files` | Vypíše soubory a podadresáře ve zvolené složce. |
| 6 | `file_info` | Zjistí typ, velikost a další údaje o souboru nebo adresáři. |
| 7 | `read_file` | Přečte textový soubor v UTF-8 nebo vybraný rozsah řádků. |
| 8 | `find_text` | Vyhledá přesný text v souborech projektu a uvede čísla řádků. |
| 9 | `write_file` | Vytvoří textový soubor nebo přepíše celý jeho obsah. |
| 10 | `replace_text` | Nahradí přesně určený úsek textu, který se v souboru vyskytuje právě jednou. |
| 11 | `apply_patch` | Použije patch pro přidání nebo cílenou úpravu jednoho souboru. |

### Spouštění a vývoj

| Č. | Nástroj | Co umí |
|---:|---|---|
| 12 | `run_command` | Spustí příkaz v shellu a vrátí výstup. Lze předat i standardní vstup. |
| 13 | `python_runtime_info` | Najde projektové virtuální prostředí, interpret Pythonu a dostupnost Pygame. |
| 14 | `run_python` | Spustí skript z projektu s využitím jeho virtuálního prostředí, pokud je dostupné. |
| 15 | `run_pygame` | Spustí Pygame bez viditelného okna a uloží snímek do `pygame.png`. |
| 16 | `toolchain_info` | Zjistí dostupné překladače pro C, C++ a Rust. |

### Lokální web a prohlížeč

| Č. | Nástroj | Co umí |
|---:|---|---|
| 17 | `web_runtime_info` | Zjistí dostupnost Node.js a místních prohlížečů. |
| 18 | `serve_project` | Zpřístupní adresář projektu přes dočasný HTTP server na localhostu. |
| 19 | `browser_test` | Zkontroluje lokálně spuštěnou stránku v prohlížeči bez viditelného okna. |
| 20 | `browser_screenshot` | Uloží snímek lokální stránky do `browser.png`. |
| 21 | `browser_open` | Na výslovnou žádost otevře lokální stránku ve výchozím prohlížeči. |

### Data, obraz a znalosti

| Č. | Nástroj | Co umí |
|---:|---|---|
| 22 | `inspect_data` | Popíše strukturu TXT, Markdownu, CSV, TSV, JSON, YAML nebo SVG do 2 MB. |
| 23 | `inspect_image` | Pomocí místního obrazového modelu popíše PNG nebo JPEG do 8 MiB. |
| 24 | `rag_search` | Vyhledá relevantní úryvky ve zvolené lokální wiki a uvede jejich zdroje. |

### Síť a veřejná data

| Č. | Nástroj | Co umí |
|---:|---|---|
| 25 | `http_get` | Načte nezpracovaný text nebo JSON z přesné veřejné URL zadané v požadavku. |
| 26 | `web_fetch` | Z vyžádané stránky získá čitelný text bez následování odkazů. |
| 27 | `bitcoin_price` | Bez potvrzení načte kurz BTC v USD, EUR a CZK z CoinPapriky a čas aktualizace. |
| 28 | `network_ping` | Jedním pingem na 8.8.8.8 ověří dosažitelnost pevného cíle. |

### Hardware

| Č. | Nástroj | Co umí |
|---:|---|---|
| 29 | `hardware_list_devices` | Vypíše nakonfigurovaná zařízení a jejich povolené akce. |
| 30 | `hardware_run_action` | Bez potvrzení provede jednu akci s `agent_allowed: true` na vybraném zařízení. |

### Nostr – účet a diagnostika

| Č. | Nástroj | Co umí |
|---:|---|---|
| 31 | `nostr_status` | Shrne aktivní profil, stav agenta, počet kontaktů a počty zpráv v databázi. |
| 32 | `nostr_public_key` | Vrátí veřejný klíč aktivního účtu ve formátu npub a hex. |
| 33 | `nostr_doctor` | Bez připojení k relé zkontroluje místní konfiguraci, kontakty a databázi. |
| 34 | `nostr_list_relays` | Vypíše obecná relé a relé pro soukromé zprávy. Volitelně ověří připojení. |
| 35 | `nostr_diagnostics` | Spojí místní kontroly s testy připojení k relé a vyhodnotí dostupnost obou skupin. |
| 36 | `nostr_inbox_check` | Porovná počty obálek na jednotlivých relé s místním archivem bez dešifrování. |
| 37 | `nostr_list_friends` | Vypíše jména povolených kontaktů z `friends.json`. |

### Nostr – příjem, historie a odesílání

| Č. | Nástroj | Co umí |
|---:|---|---|
| 38 | `nostr_sync` | Stáhne nedávné soukromé zprávy z relé do místního archivu a vrátí počet nových záznamů. |
| 39 | `nostr_list_messages` | Vypíše aktuální příchozí požadavky novější než poslední zpráva odeslaná danému kontaktu. Výchozí výběr zahrnuje jen nevyřízené. |
| 40 | `nostr_get_message` | Načte jednu oprávněnou příchozí zprávu podle místního ID včetně stavu vyřízení. |
| 41 | `nostr_conversation` | Zobrazí posledních 1 až 20 zpráv oběma směry s vybraným kontaktem. Výchozí počet je 10. |
| 42 | `nostr_mark_handled` | Uloží výsledek zpracování zprávy a označí ji jako vyřízenou. |
| 43 | `nostr_reply` | Bez potvrzení odešle výsledek vyřízené zprávy jejímu ověřenému odesílateli. |
| 44 | `nostr_send_friend` | Bez potvrzení odešle vyžádanou novou soukromou zprávu jmenovanému kontaktu z whitelistu. |

### Vzdálená konzole přes Nostr

| Příkaz v interaktivní relaci Super agenta | Výsledek |
|---|---|
| `/nostr on` | Zapne příjem nových soukromých zpráv na pozadí. Agent se při čekání na řádku `You:` probudí bez Enteru. |
| `/nostr status` | Ukáže místní stav přijímače a počet naslouchajících relé z celkového počtu. Při výpadku vypíše i poslední chybu. |
| `/nostr off` | Zastaví přijímač a uvolní historii vzdálených konverzací v paměti. Zprávy v SQLite zůstanou uložené. |
| `/nostr` | Jednou synchronizuje a zpracuje aktuální dávku čekajících zpráv. |
| `/nostr last` | Výslovně zopakuje nejnovější ověřený požadavek bez ohledu na předchozí vyřízení. |

**Zelené `You:`** znamená, že alespoň jedno připojené relé odpovědělo na odběr zpráv událostí nebo oznámením konce historie (EOSE). Při vypnutí, připojování nebo ztrátě všech spojení má řádek běžnou barvu. Příkaz `/nostr status` funguje i v terminálu bez barev a nevolá model ani síť.

Po zapnutí pošli z kontaktu ve `friends.json` například „Jaký je kurz BTC?“ a potom „Kolik je to v korunách za půl bitcoinu?“. Každý veřejný klíč má vlastní krátkou historii posledních dvou výměn, oddělenou od místní konzole. Odpověď jde původnímu odesílateli. Text v terminálu můžeš dál psát. Když přijde požadavek uprostřed rozepsaného řádku, editor po dokončení obnoví jeho obsah i pozici kurzoru.

Příjem běží v samostatném vlákně. Model a nástroje vykonávají úlohy postupně. Další zpráva počká na dokončení aktuálního kroku konverzace. Stejně tak `/nostr off` nezruší právě běžící akci. Když relé vypadnou, přijímač spojení obnovuje. Opakovaně doručené obálky téže zprávy neznamenají další úkol.

Živý režim vyžaduje interaktivní terminál a povolenou Nostr politiku. Spouští pouze zprávy uložené nově a vytvořené od okamžiku zapnutí podle času odesílatele. Při rozdílných hodinách zkontroluj schránku ručně. Změna projektu nebo ukončení konzole zastaví příjem. V nové relaci je standardně vypnutý. Režim `observe` jej nepovoluje.

V konzoli Super agenta zadej **`/nostr`**. James jednou synchronizuje schránku a vybere nejnovější čekající zprávy ověřených kontaktů podle limitu `agent.max_list_messages` v `cli_nostr.json` (aktuálně 5). Vybranou dávku předá agentovi od nejstarší zprávy po nejnovější. Agent se pokusí vyřídit každou zvlášť a odpovědět jejímu odesílateli. Při prázdné frontě skončí bez opakování starých úkolů. Pro další dávku zadej příkaz znovu.

Z ověřeného účtu pošli například „Rozsviť LED na test-led“. Při zpracování zprávy má agent spustit `led-on`, uložit výsledek přes `nostr_mark_handled` a jednou odpovědět přes `nostr_reply`. Pokud odpověď nechceš, přidej „neodpovídej“. Pro zhasnutí použij `led-off`. Akce `led-toggle` je v [devices.json](../devices.json) povolená pouze pro ruční použití.

Každé opakování `/nostr last` může znovu provést fyzickou akci a odeslat odpověď. Pro běžnou průběžnou komunikaci stačí jednou zadat `/nostr on`.

Pro dotaz „Co mám vyřídit?“ použij `nostr_sync` a poté `nostr_list_messages`. Pro „Ukaž konverzaci s holinky“ použij `nostr_conversation`. Prázdná fronta úkolů může mít za sebou dlouhou konverzaci. Archiv slouží pouze ke čtení.

### Opakovaný test poslední zprávy

V konzoli Super agenta použij `/nostr last`, „proveď poslední“ nebo „načti a proveď poslední“. James synchronizuje schránku a vybere jedinou nejnovější příchozí zprávu pro aktivní profil od kontaktu z whitelistu. Rozhoduje čas vytvoření zprávy, při shodě čas uložení a místní ID. Tři stejné texty tedy vedou k jedinému provedení. Nové zadání příkazu umožní stejnou zprávu provést znovu i po odpovědi nebo při nule nových zpráv.

„Načti nostr zprávy a vykonej“ dá přednost běžné frontě. Když je prázdná, použije poslední ověřenou zprávu. Pro pouhou kontrolu použij „Vypiš čekající zprávy“.

Stav je v tabulce `nostr_messages` databáze určené přes `db_path` v `cli_nostr.json`. Sloupce `handled_at` a `handling_report` obsahují čas a popis posledního vyřízení. Samotné označení nedokládá úspěch. `replied_at` a `reply_status` evidují první pokus o odpověď. Další odpovědi mají vlastní odchozí záznamy. Stav `superseded` se počítá podle novější odchozí zprávy a není příznakem vyřízení.

### Nostr – vyhledávání a stav zpráv

| Č. | Nástroj | Co umí |
|---:|---|---|
| 45 | `nostr_search_history` | Vyhledá text u jednoho kontaktu podle směru a data uložení v UTC (YYYY-MM-DD včetně mezí). Vrací až 20 úryvků. |
| 46 | `nostr_queue_summary` | Bez obsahu zpráv vyčíslí vyřízené, překonané pozdější odpovědí, čekající a viditelné požadavky. Zohlední okno posledních 20 záznamů i limit výpisu. |
| 47 | `nostr_delivery_status` | Pro poslední odeslanou zprávu kontaktu nebo konkrétní místní ID vrátí uložený stav a potvrzující relé. Přijetí relé nedokládá přečtení adresátem. |

### Modely, porovnání a měnové kurzy

| Č. | Nástroj | Co umí |
|---:|---|---|
| 48 | `ollama_status` | Přes [Ollama API](https://docs.ollama.com/api/ps) zjistí načtené modely, jejich velikost a využití VRAM v bajtech. |
| 49 | `compare_files` | Porovná dva texty v UTF-8 do 512 KiB každý. Sjednotí konce řádků a ignoruje BOM. Vrátí rozdíly s čísly řádků do 12 000 znaků. |
| 50 | `exchange_rate` | Přepočítá částku podle [kurzovního lístku ČNB](https://www.cnb.cz/en/financial-markets/foreign-exchange-market/central-bank-exchange-rate-fixing/central-bank-exchange-rate-fixing/daily.txt) s datem platnosti. Výchozí částka je 1 a cílová měna CZK. |

### Zkratky a skilly

| Č. | Nástroj | Co umí |
|---:|---|---|
| 51 | `shortcut_list` | Vypíše akce, modifikátory, aliasy a funkční zkratky. Volitelný parametr `query` hledá v názvech. |
| 52 | `shortcut_run` | Zpracuje `command`, například `/summarize /table text`. Vrátí modelu instrukce pro aktuální odpověď nebo spustí odpovídající funkci. |
| 53 | `skill_list` | Najde místní balíčky a vypíše názvy, popisy a případné chyby jejich hlaviček. |
| 54 | `skill_load` | Načte postup podle `name`, doporučené zkratky a seznam nástrojů nedostupných v aktuálním běhu. |
| 55 | `skill_read` | Přečte textovou přílohu podle `name` a relativní cesty `path`, například `nostr` a `references/status.md`. |

### Místní dokumentace a nápověda

| Č. | Nástroj | Co umí |
|---:|---|---|
| 56 | `docs_sources` | Vypíše dostupné zdroje, přípony, limit velikosti a zapnutí průchodu podadresáři. |
| 57 | `docs_list` | Vypíše až 100 dokumentů jednoho zdroje. Pro další stránku zvyš `offset` o 100. |
| 58 | `docs_search` | Vyhledá doslovný výraz bez rozlišení velikosti písmen. Vrátí až 20 úryvků se zdrojem, cestou a číslem řádku. Volitelný `source` omezí hledání. |
| 59 | `docs_read` | Načte dokument podle `source` a `path`. Volitelné `start_line` a `end_line` počítá od 1 včetně obou mezí. |
| 60 | `docs_outline` | Ukáže nadpisy Markdownu s čísly řádků nebo klíče, typy a velikosti kolekcí na první úrovni JSON. |

### Archiv úloh

| Č. | Nástroj | Co umí |
|---:|---|---|
| 61 | `db_read` | Načte bez potvrzení jeden záznam z hlavní databáze podle přesného kladného ID. Vrátí `id`, `datetime`, `project`, `model`, `prompt` a `answer`. |

V konzoli Super agenta zadej například `/db 1254`. James rovnou vypíše záznam a ponechá ho v kontextu pro další otázku, například „Shrň tu odpověď do tří bodů.“ Zadat můžeš také „Načti záznam 1254 a porovnej ho s aktuálním řešením.“

ID odpovídá sloupci `tasks.uid` v databázi určené nastavením `main_db`. Archiv zahrnuje i jiné projekty. Ověřené kontakty přes Nostr mohou získat výsledek bez potvrzení v konzoli. Nástroj nepřijímá SQL, cestu k souboru, seznam ani rozsah ID. Nevrací systémové instrukce ani interní parametry. Uložené zadání a odpověď slouží jako podklad.

V samostatném Chatu zůstává původní význam `/db ID`, který použije jen uloženou odpověď.

## Jak získat radu

~~~text
/docs
/docs nostr
/help nostr
/help /rag
/help bitcoin_price
/faq ollama
$james Jak přidám vlastní skill a ověřím, že se načetl?
~~~

`/docs` vypíše zdroje a `/docs nostr` soubory v daném zdroji. Samotné `/help` nebo `/hlp` zobrazí ovládání konzole. S tématem hledá `/help` ve všech zdrojích, zatímco `/faq` hledá pouze ve FAQ. Pro otázku celou větou použij `$james` nebo se zeptej přirozeně. Agent má ověřit postup v dokumentaci a uvést soubor a řádky.

Dokumentaci lze číst bez potvrzení z konzole i při zpracování požadavků ověřených kontaktů. Funguje i s vypnutým RAG. Příklady příkazů v souborech slouží jako podklad pro odpověď.

### Přidání zdroje

V [agent/documentation.json](../agent/documentation.json) jsou zdroje `james` (návody), `nostr`, `help` (vybrané soubory ze složky james), `commands` (katalog zkratek) a `faq`. Do pole `sources` můžeš přidat například tuto položku:

~~~json
{
  "name": "manualy",
  "path": "doc_manualy",
  "recursive": true,
  "files": ["README.md", "instalace/windows.txt", "priklady/volby.json"]
}
~~~

Cesta vychází z kořene Jamese. Seznam `files` je volitelný a používá přesné relativní cesty s lomítky. Bez něj se zpřístupní všechny vyhovující dokumenty ve zdroji. Přidávej jen obsah určený všem oprávněným kontaktům. Do smíšených adresářů vždy nastav `files`. Automatické filtry nedokážou rozpoznat každé tajemství.

[Čtečka dokumentace](../lib/wrapp_docs.py) načítá nastavení při každém dotazu. Podporuje UTF-8, přípony .md, .txt a .json a soubory do 512 KiB. Přeskočí odkazy, skryté názvy začínající tečkou a známé citlivé soubory. Hodnota `"enabled": false` vypne celou vrstvu.

## Rychlý začátek

~~~text
/hlp
/cmd
/cmd table
/summarize /table Shrň poslední odpověď do tabulky.
/cs /short Zkrať předchozí vysvětlení.
/skills
$nostr Proč je fronta prázdná, když archiv hlásí nevyřízené zprávy?
$bitcoin Kolik korun odpovídá 50 000 satoshi?
/skill python
Najdi příčinu poslední chyby importu.
/skill off
~~~

`$název` vybere postup pro jediný požadavek a má přednost před aktivním skillem. `/skill název` platí pro další zadání v relaci až do změny nebo `/skill off`. Bez ruční volby může model sám vybrat vhodný postup. `/skill reload` obnoví přehled v systémovém promptu bez smazání konverzace. `/skills` zobrazí i chyby při načítání.

### Který příkaz co spouští

Textové zkratky vycházejí ze [společného katalogu Chatu](../assistant/commands/sc.json). Pro jednu odpověď lze zvolit jednu hlavní akci, kompatibilní modifikátory a nejvýše jednu personu. Model provede transformaci v aktuálním tahu. Překladové zkratky `/en2cs` a `/cs2en` berou zbytek řádku doslova.

| Vstup | Chování v Super agentovi |
|---|---|
| `/cat`, `/add`, `/files`, `/ls`, `/find` | Čtení a hledání v aktivním projektu. Výstup se použije v konverzaci agenta. |
| `/url`, `/chunk`, `/ask` | Načtení výslovně zadané URL nebo hledání ve vybrané wiki. |
| `/img`, `/ocr` | Popis nebo přepis textu z obrázku přes `inspect_image`. |
| `/ctx` | Údaje o relaci přes `session_info`. |
| `/db ID` | Bez potvrzení načte jediný záznam z archivu úloh. |
| `/say text`, `/whisper soubor.mp3`, `/voice` | Po potvrzení v konzoli přečte text, přepíše MP3 nebo nahraje a přepíše hlas. |

Ověřený přímý požadavek z Nostru může použít stejné skilly a nástroje. Příkazy z archivu se nevykonávají. Řízení místní relace zůstává v konzoli. Patří sem `/bye`, `/clr`, `/proj`, `/mod`, `/rag`, `/debug`, `/tool` a trvalý výběr skillu. Změna projektu nebo wiki zahájí novou konverzaci. `/task` a `/bot` převezmou textové instrukce vybrané předvolby, model se mění přes `/mod`. Předvolbu vypne `/task off` nebo `/bot off`.

### Dodané skilly

| Název | Použití |
|---|---|
| [nostr](../skills/nostr/SKILL.md) | Rozlišení historie, fronty, synchronizace a doručení. [Výklad stavů](../skills/nostr/references/status.md) se načte podle potřeby. |
| [diagnostics](../skills/diagnostics/SKILL.md) | Kontrola dostupnosti Ollamy, načteného modelu a využití VRAM. |
| [bitcoin](../skills/bitcoin/SKILL.md) | Převod BTC a satoshi s uvedením zdroje a času kurzu. |
| [python](../skills/python/SKILL.md) | Výběr interpretu, reprodukce chyby a ověření opravy. |
| [research](../skills/research/SKILL.md) | Porovnání údajů z místní wiki a zadaných webových zdrojů. |
| [james](../skills/james/SKILL.md) | Nápověda k Jam3$, zkratkám, nastavení a diagnostice podle místních návodů a FAQ. |

### Jak přidat vlastní skill

Vytvoř například `skills/denni-report/SKILL.md` v UTF-8. Název adresáře a pole `name` musí souhlasit. Použij malá písmena a–z, číslice a spojovníky. Povinné jsou název, popis a neprázdný postup. Část `metadata` je volitelná.

~~~markdown
---
name: denni-report
description: Souhrn dostupnosti Ollamy a počtu čekajících zpráv bez jejich obsahu.
metadata:
  tools: [ollama_status, nostr_queue_summary]
  shortcuts: [table]
---

Zjisti načtené modely a počet viditelných požadavků. Uveď je v tabulce.
Pokud některý dotaz selže, označ hodnotu jako nezjištěnou.
~~~

V konzoli zadej `/skill reload` a potom `$denni-report Připrav souhrn.` Do systémového promptu se načte jen název a popis. Přístup k přílohám vede přes `references/`, `templates/` nebo `assets/`. Limit souboru je 64 KiB. Wrapper neprovádí přiložené skripty. Deklarace nástrojů slouží ke kontrole dostupnosti a nerozšiřuje oprávnění.

Implementace je v [wrapp_skills.py](../lib/wrapp_skills.py) a [wrapp_shortcuts.py](../lib/wrapp_shortcuts.py). Pro YAML hlavičky je potřeba PyYAML z `requirements.txt`.
