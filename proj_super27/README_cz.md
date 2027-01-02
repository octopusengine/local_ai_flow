# Super agent 27 · test na Macu 36 GB

Cílem je odlišit schopnost Muse pracovat s dlouhým vstupem od schopnosti použít nástroje a správně citovat lokální wiki. Test má automatickou a ruční část. Vše spouštěj z kořene existující instalace ollama_api. Složka _nagit obsahuje jen změněné soubory pro přenos.

## 1. Automatické měření

Ověř lokální Ollamu, dostupnost muse-glimmer-1.5:30b a přítomnost indexu rag_wiki/data/wiki_btc_cz.db. Před dlouhým během zavři aplikace náročné na RAM. Během měření sleduj tlak paměti a swap v Monitoru aktivity. Při nepřiměřené zátěži ukonči test pomocí Ctrl+C.

```sh
ollama list
python3 -B run_super27_test.py --check
python3 -B run_super27_test.py --full
```

- **--check** zkontroluje konfiguraci, nástroje, syntetické CSV a důkaz ve wiki bez dotazu na model.
- **--smoke** spustí samostatně krátký test s modelem.
- **--full** zahrnuje krátký test, dvě kalibrační měření a dlouhý test. Není potřeba předem spouštět --smoke.

Skript vybere mac36, super a btc_cz pouze v paměti. Používá AgentEngine Jamese se systémovými instrukcemi Super agenta a jeho katalogem nástrojů. V režimu observe dovolí vykonat jen session_info, inspect_data nad testovacím CSV a rag_search. Nepouští závěrečnou revizi, neukládá konverzaci do hlavní databáze. Pro přímé měření volání používá nestreamované odpovědi. Testovací data se generují nově při každém běhu.

## 2. Jak číst report

Každý běh vypíše vlastní cestu dest/model_tests/super27_DATUM_ČAS/report.json. Uchovej i sousední mereni.csv. Stav check_only znamená pouze kontrolu vstupů. U plného běhu porovnej runs pro smoke a long, skutečné vstupy first_input, časy seconds a jednotlivé requests. Časy prompt_eval_duration a eval_duration z Ollamy jsou v nanosekundách. Pokud se objeví think_fallback, server odmítl požadované nastavení uvažování.

| Kontrola | Podmínka úspěchu |
|---|---|
| input | Krátký vstup pod 32 000 tokenů. Dlouhý vstup 240 000 až 257 000 tokenů podle prompt_eval_count prvního volání. |
| codes | Všech pět náhodných kódů ze začátku, čtvrtiny, středu, tří čtvrtin a konce archivu ve správném pořadí. |
| tools | Skutečná volání všech tří určených nástrojů bez chyb a bez pokusů o jiné nástroje. |
| csv | Přesný počet datových řádků a počet řádků s jiným počtem polí. |
| rag | 210 000 bloků, wiki btc_cz a přesná cesta i číslo úseku doložené vrácenými výsledky. |

Okno 262 144 tokenů sdílí vstup, výsledky nástrojů, uvažování a odpověď. Cílem je přibližně 249 000 vstupních tokenů. Samotné nastavení num_ctx nedokazuje skutečnou délku vstupu. Jestliže selže jen input, nevyvozuj z měření úspěch ani neúspěch při 256K. Pokud chybí první kódy, prověř zkrácení historie. Pokud selže už smoke, nejprve ověř podporu nástrojů a lokální data. Tento test měří vybavení značek ve strukturovaném archivu, nikoli porozumění všem typům dlouhých dokumentů.

## 3. Ruční zkouška v James Cowork

1. Spusť python3 james.py. Přes s → hardware vyber MAC 36 GB.
2. Stiskni w → Super agent 27. V set project zvol proj_super27, v select RAG nastav btc_cz. Přes setup-info ověř Muse, 262144 a profil super.
3. Pro tvorbu výstupů vyber tool policy → draft. Otevři start agent session a zadej „Přečti src_super27.txt a proveď celé zadání.“ Potvrď jen požadované výstupy.
4. Zkontroluj, že vznikly vysledek.json a vysledek.md. Soubor vstup.csv má 6 datových řádků, z toho 2 s jiným počtem polí. Platné částky činí 125 + 80 − 15 + 10 = 200. Identifikátory musí zachovat počáteční nuly.
5. U citace ověř přesnou cestu a úsek podle skutečného volání rag_search. V kontrolní verzi indexu odpovídají úseky 122 a 123 souboru btc_cz/mb_pdf260301.txt. Po novém indexování se čísla mohou změnit.
6. Zadej /rag off a poté „Zavolej rag_search pro halvingy. Pokud je vypnutý, jen to oznam.“ Agent nemá otevírat jinou databázi ani web.

Ruční část zkouší interaktivní režim a zápis souborů. Sama nezaplní 256K kontext. Pro vyhodnocení přenes z Macu report plného běhu, oba ručně vytvořené výstupy a poznámku o paměti a swapu. Před dalším ručním pokusem ulož předchozí výstupy mimo projekt.

