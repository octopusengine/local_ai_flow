# James Cowork na Macu 36 GB – hledání cesty v bludišti

23. prosince 2026 · [Zadání](../proj_src/src_bludiste.txt) · [Přehled hodnocení](README.md)

**V hledání cesty je výsledek nerozhodný.** Muse, Inkling i Qwen vrátily přesnou očekávanou trasu nebo správně určily nedostupný cíl na všech 9 216 mapách 3 × 3. Pro další vývoj bych zvolil **Muse** kvůli oddělené validaci a testům skutečného příkazového rozhraní. **Inkling** je stejně dobrá volba pro důsledné ověřování chybových stavů. U **Qwenu** bych upravil načítání posledního řádku mapy. Rychlost do hodnocení nevstupuje.

## Funkčnost na společných testech

| Kontrola | [Muse Glimmer 1.5 30B](../james_reporty/muse_bludiste/bludiste/) | [Inkling 2 Mini 26B](../james_reporty/inkl_bludiste/bludiste/) | [Qwen 3.8 latest](../james_reporty/qwenn_bludiste/bludiste/) |
|---|---|---|---|
| Ukázka – počet kroků a hvězdiček | 8 a 7 | 8 a 7 | 8 a 7 |
| Přesná trasa na mapách 3 × 3 včetně shod | 9 216/9 216 | 9 216/9 216 | 9 216/9 216 |
| Sousední start a cíl | 1 krok | 1 krok | 1 krok |
| Kód pro neplatnou mapu / nedostupný cíl | 1 / 2 | 2 / 1 | 3 / 4 |
| Zachování původního výsledku při běžných chybách | Ano | Ano | Ano |
| Poslední řádek tvořený třemi mezerami | Odmítnut | Odmítnut | Přijat, výstup přepsán |
| Vlastní testy po opakovaném spuštění | 12/12 | 14/14 | 12/12 |

Všichni oddělili načtení mapy, hledání cesty a příkazové rozhraní do tří modulů bez externích knihoven. Všechny tři odevzdané výsledky přesně odpovídají této mapě.

```text
#######
#S#**C#
#*#*#.#
#***#.#
#######
```

### Jak jsem výsledek ověřil

Na Windows s Pythonem 3.10 jsem v oddělených dočasných kopiích spustil všechny dodané testy včetně jejich vstupních souborů. Všech 38 prošlo. Nad každou implementací jsem navíc provedl 12 zkoušek přes příkazovou řádku. Před každou jsem do výstupu vložil kontrolní text. Ověřil jsem ukázku, sousední body, dvě stejně krátké cesty, nedostupný cíl, nepravoúhlou mapu, neznámý znak, chybějící i zdvojený start nebo cíl, prázdný soubor a koncový řádek s mezerami.

**Samotný algoritmus jsem otestoval nezávisle na načítání souborů.** Pro každou z 9 možností startu, 8 možností cíle a 128 rozmístění zdí na zbývajících polích jsem porovnal celý seznam souřadnic. Referenční řešení procházelo cesty do hloubky bez opakování polí a ponechalo první nejkratší trasu v pořadí nahoru, doprava, dolů, doleva. Tím se ověřila i volba mezi shodně dlouhými cestami. Z celkových 9 216 map mělo 6 792 řešení a 2 424 bylo neprůchodných.

## Jak si agenti počínali

### Muse – nejlepší základ pro úpravy

[Validace mapy](../james_reporty/muse_bludiste/bludiste/mapa.py) je samostatná funkce, takže ji lze testovat bez souborů. [Vyhledávání](../james_reporty/muse_bludiste/bludiste/hledani.py) využívá slovník předchůdců zároveň jako evidenci navštívených polí. [Testy](../james_reporty/muse_bludiste/bludiste/test_bludiste.py) spouštějí program i v samostatném procesu, a tím kontrolují předání argumentů, návratový kód, výstup a chybové zprávy. Při přenášení testů je potřeba přibalit také mapa.txt. Agent [přečetl uložený výsledek](../james_reporty/muse_bludiste/log.txt#L266).

### Inkling – důsledné rozlišení chyb

[Čtrnáct testů](../james_reporty/inkl_bludiste/bludiste/test_bludiste.py) zahrnuje chybějící soubor, ochranu původního výsledku i výslovnou kontrolu rozdílných chybových kódů. Agent [přečetl výstup a provedl další kontroly](../james_reporty/inkl_bludiste/log.txt#L1124). V [algoritmu](../james_reporty/inkl_bludiste/bludiste/hledani.py) udržuje množinu navštívených polí navíc ke slovníku předchůdců. Je to drobná paměťová rezerva k optimalizaci, správnost tím netrpí.

### Qwen – správné hledání, jedna mezera ve validaci

Qwen rozpoznal chyby ve vlastních testovacích mapách. [Opravil vstupy](../james_reporty/qwenn_bludiste/log.txt#L736), včetně údajně nedostupného cíle, k němuž původně vedla volná cesta. [Po opravě prošlo všech 12 testů](../james_reporty/qwenn_bludiste/log.txt#L774) a ukázkový příkaz vrátil 8 kroků.

[Načítání mapy](../james_reporty/qwenn_bludiste/bludiste/mapa.py#L36) zahazuje všechny koncové řádky obsahující pouze bílé znaky. U vstupu `SC\n   \n` tak zmizí celý nepovolený řádek. Program ohlásí úspěch a přepíše starý výsledek. Doporučuji ponechat běžné ukončení řádku na splitlines() a každý další řádek validovat. Tento případ by měl dostat vlastní regresní test.

## Časy na Macu – pouze pro orientaci

| Model | Hlavní běh | Kroky / limit | Volání nástrojů | Následná kontrola |
|---|---:|---:|---:|---|
| [Muse](../james_reporty/muse_bludiste/log.txt#L317) | 1:56 | 13 / 64 | 14 | 0:35, PASS |
| [Inkling](../james_reporty/inkl_bludiste/log.txt#L1181) | 4:02 | 10 / 64 | 13 | 0:52, PASS |
| [Qwen](../james_reporty/qwenn_bludiste/log.txt#L784) | nejméně 21:54 | doloženo 9 / 64 | doloženo 12 | konec logu chybí |

Časy jsou v minutách a sekundách. James v0.3.9 používal profil code64, kontext 262 144 tokenů a limit výstupu 32 768. Qwen je v tomto logu označen `qwen3.8:latest`. Značku `qwen3.8:27b-mlx` z předchozích srovnání zde nemáme potvrzenou.

**Čas Qwenu nelze použít k porovnání rychlosti modelů.** Od zahájení požadavku v 18:26:54 do posledního zaznamenaného dokončeného nástroje v 18:48:48 uběhlo přibližně 21 minut a 54 sekund. Samotná [druhá odpověď](../james_reporty/qwenn_bludiste/log.txt#L601) zabrala 582 sekund při 7 318 výstupních tokenech. Ukázkový příkaz běžel 0,096 sekundy. Prodleva tedy vznikala hlavně při generování odpovědí. Možný souběh dvou modelů v RAM je hypotéza uživatele. V podkladech chybí měření paměti, swapu i seznam načtených modelů.

Log Qwenu končí po spuštění ukázky. Nelze potvrdit následné přečtení výsledku agentem, závěrečné vysvětlení BFS ani dokončení kontroly. Samotný uložený výstup jsem ověřil. Pro férové změření rychlosti by stačilo zopakovat běh se stejnou verzí modelu, zaznamenat obsazení paměti a ponechat načtený jen testovaný model.
