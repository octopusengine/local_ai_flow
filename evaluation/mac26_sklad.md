# James Cowork na Macu 36 GB – skladový deník

23. prosince 2026 · James v0.3.9 · [Zadání](../proj_src/src_sklad.txt) · [Přehled hodnocení](README.md)

**Pro tento typ zpracování dat bych vybral Muse Glimmer.** Na dokončení potřeboval deset kroků, ověřil všechny tři chybějící mezisoubory a jako jediný dodržel pravidlo prvního výskytu ID i u vadného prvního řádku. Qwen dokončil hlavní běh jen o 1,6 sekundy později. Rozhodující rozdíl je v tom, zda se lze spolehnout na výsledný přehled při neúplných datech.

## Výsledky tří běhů

| Pořadí a model | Hlavní běh | Kroky / limit | Volání nástrojů | Kontrola navíc | Celkem s kontrolou |
|---|---:|---:|---:|---:|---:|
| 1. [Muse Glimmer 1.5 30B](../james_reporty/sklad_bak/muse_sklad/log.txt#L358) | 1:41 | 10 / 64 | 13 | 0:32 | 2:13 |
| 2. [Inkling 2 Mini 26B](../james_reporty/sklad_bak/inkl_sklad/log.txt#L624) | 2:11 | 16 / 64 | 18 | 0:18 | 2:29 |
| 3. [Qwen 3.8 27B MLX](../james_reporty/sklad_bak/qwenn_sklad/log.txt#L473) | 1:43 | 17 / 32 | 23 | 0:50 | 2:33 |

Časy v minutách a sekundách vycházejí ze souhrnů v logu. Všechny tři běhy skončily stavem completed a automatická kontrola u všech uvedla PASS. Pořadí dává přednost správnosti výsledku a chování při chybách před rychlostí.

Všechny modely začínaly se stejným zadáním a bez řešení ostatních. Použily profil code64 s oknem 262 144 tokenů, limitem výstupu 32 768 a teplotou 0,3. Qwen běžel dříve s nižším limitem kroků. Všichni skončili nejpozději v kroku 17, takže by se vešli i do 32 kroků. Jde o jeden běh každého modelu. Shodu verzí systémových instrukcí nelze z logů potvrdit.

## Co prošlo na všech třech řešeních

Na izolovaných kopiích jsem v Pythonu 3.10 na Windows spustil skripty z nadřazené složky. Každá kopie začínala pouze se třemi skripty a vstupním CSV. Vygenerované soubory jsem mezi kroky ponechal, aby další skript skutečně četl výstup předchozího.

- Ukázka dala pět pohybů v pořadí ID 1 až 5. Import odhalil duplicitu na řádku 5 a nečíselnou změnu na řádku 8. Výpočet zamítl ID 4 a skončil na **caj 6, kava 7**.
- Při druhém spuštění byly všechny čtyři výstupní soubory každého řešení bajtově shodné s prvním během.
- Vstup pouze s hlavičkou vytvořil prázdný sklad. U řady změn +10, −11, −10, −1, +2 pro jedinou položku všechny skripty správně zamítly ID 2 a 4, povolily pokles na nulu a skončily se dvěma kusy.

## Kde se výsledky rozešly

| Kontrola | Muse | Inkling | Qwen |
|---|---|---|---|
| Chybí pohyby.json nebo stav.json | Chyba, kód 1 | Chyba, kód 1 | Chyba, kód 1 |
| Chybí chyby.csv | Kód 1, přehled zachován | Kód 1, přehled zachován | Kód 0, přehled přepsán, uvedeno „Žádné.“ |
| První výskyt ID má vadnou změnu, druhý je platný | Stav 3, dvě chyby | Stav 8, jedna chyba | Stav 8, jedna chyba |
| Přehled v dodané složce | [Ano](../james_reporty/sklad_bak/muse_sklad/sklad/prehled.md) | Chybí, podařilo se ho znovu vytvořit | [Ano](../james_reporty/sklad_bak/qwenn_sklad/sklad/prehled.md) |

### Proč je důležité pořadí validace

Tento doplňkový vstup rozlišuje první výskyt od prvního platného výskytu.

```csv
id,polozka,zmena
1,x,abc
1,x,5
2,x,3
```

Podle doslovného zadání „ponech první výskyt“ je první řádek dat neplatný a další řádek se stejným ID duplicitní. Zbývají tři kusy. Inkling a Qwen evidují ID až po úspěšné kontrole změny, takže druhý výskyt přijmou. Pokud by cílem byl první **platný** výskyt, osm kusů by odpovídalo tomuto jinému pravidlu.

## Jak agenti pracovali

### Muse – nejlepší kontrola návaznosti souborů

[Import](../james_reporty/sklad_bak/muse_sklad/sklad/importuj.py#L58) si zapamatuje ID před kontrolou změny. Agent v původním běhu [ověřil všechny tři chybějící soubory](../james_reporty/sklad_bak/muse_sklad/log.txt#L283) a obnovil výsledky. Výstup je stručný, důvod chyby má vlastní sloupec a ID je samostatně dohledatelné. Pro případné rozšíření na vážené zboží by bylo nutné změnit převod množství na celá čísla.

### Inkling – dobrá diagnostika a nejpodrobnější evidence chyb

Agent [odhalil a opravil](../james_reporty/sklad_bak/inkl_sklad/log.txt#L387) volání list.append se dvěma argumenty, znovu spustil přehled a [porovnal všechny čtyři výstupy](../james_reporty/sklad_bak/inkl_sklad/log.txt#L532). Jeho [chyby.csv](../james_reporty/sklad_bak/inkl_sklad/sklad/chyby.csv) rozlišuje typ chyby a konkrétní důvod, což se hodí pro další zpracování. [Import](../james_reporty/sklad_bak/inkl_sklad/sklad/importuj.py#L64) přijímá i desetinné změny. Slabinou je výše popsaná duplicita.

V předané složce chybí prehled.md. [Výpis na Macu](../james_reporty/sklad_bak/inkl_sklad/log.txt#L582) ho ale uvádí a při novém spuštění vznikl. Příčinu chybějící kopie nelze z podkladů určit.

### Qwen – rychlý základ, riziko zavádějícího přehledu

Při prvním testu chybějícího souboru [spustil příkaz z nesprávné složky](../james_reporty/sklad_bak/qwenn_sklad/log.txt#L311), následně test zopakoval správně. Zásadní problém je v [načtení chyb importu](../james_reporty/sklad_bak/qwenn_sklad/sklad/prehled.py#L33). Když soubor chybí, zůstane seznam chyb prázdný. Přehled pak tvrdí, že žádné nebyly, a přepíše i dřívější správný výstup. To je důvod třetího místa. Menší překlepy v názvech polí `radkek` a `zamtinute_id` navíc komplikují napojení dalších skriptů.

## Doporučení pro další testy Cowork

Do kontrol vícekrokových úloh bych přidal dvě pravidla. Každý povinný mezisoubor jednou samostatně vynechat a ověřit návratový kód i zachování posledního správného výsledku. U duplicit přidat případ, kdy první záznam neprojde validací. Tyto dvě zkoušky odhalily rozdíly, které původní ukázka ani automatická kontrola nezachytily.
