# Lokální modely na Macu s 36 GB RAM: listopad 2026

Aktualizováno 29. 11. 2026 podle `mac_report2`. Srovnání [`inkling-2-mini:26b-a5b-nvfp4`](inkling-2-mini.md) a `qwen3.8:latest`; starší rozbor z `mac_report` je zachován níže jako historická příloha.

## Aktuální výsledek a změna verdiktu

**Inkling s limitem 2048 výrazně zlepšil úplnost odpovědí; původní závěr založený na 1024 tokenech byl pro jeho praktickou použitelnost příliš nepříznivý.** Anglickou obecnou sadu nyní dokončil 6/6, českou 5/6. Při limitu 8192 dokončil obě 6/6. Prázdné odpovědi tak nejsou neměnnou vlastností tohoto nasazení. Vyšší rozpočet ale neřeší věcnou přesnost: zejména historie zůstává velmi slabá a překlady mají jazykové chyby.

Qwen3.8 zůstává podle dodaných výsledků lepší první volbou pro tento složitý překlad a obezřetnější volbou pro obecné znalostní odpovědi. Také jeho odpověď o králích potřebuje kontrolu. **Inkling je prakticky použitelný pro krátké přesné úlohy, extrakci, formátování a zdejší obrazové prompty.** V těchto nových cílených testech ovšem chybí běh Qwenu, takže nelze prokázat prvenství Inklingu.

Doporučený výchozí limit Inklingu pro tato flow je **2048**. Hodnota **8192 je doložená možnost pro opakování prázdné odpovědi**, ale nikoli automatická záruka kvality nebo rychlosti. V testované české historii přinesla místo prázdného výstupu dlouhou a chybnou odpověď.

## Technické vyhodnocení mac_report2/log.txt

### Rozsah a nastavení

Nový log obsahuje šest flow z 29. 11. 2026, přibližně 15:46–15:57: cílenou sadu 11 úloh při 2048 a 8192 a obecnou sadu šesti otázek v EN/CZ při obou limitech. Celkem bylo odesláno **46 modelových požadavků**, z nichž **45 mělo neprázdnou finální odpověď**. Jediný prázdný výstup je CZ Q5 při 2048; log jej hlásí dvěma WARN řádky, které patří témuž selhání. Neobsahuje ERROR ani přerušení flow. Požadované nastavení všech běhů: `num_ctx: 4096`, teplota 0, seed 123, repeat penalty 1,1, `think: false`. Liší se `num_predict: 2048` a `8192`.

**8K zde znamená výstupní rozpočet, nikoli kontext.** Všech šest nových flow má kontextový limit 4096. Bez surových API metrik není ověřeno, kolik tokenů se skutečně generovalo, zda vznikal oddělený thinking obsah nebo jak runtime hospodařil s kontextem při delším generování.

| Nové flow | Výstupní limit | Modelové odpovědi | Doba celého flow |
| --- | ---: | ---: | ---: |
| `flow_test_inkling.txt` | 2048 | 11/11 neprázdných | 40,6 s |
| `flow_test_inkling_8k.txt` | 8192 | 11/11 neprázdných | 32,6 s |
| `flow_mod_inkling.txt` | 2048 | 6/6 dokončených | 100,2 s |
| `flow_mod_inkling_cz.txt` | 2048 | 5/6 dokončených | 115,4 s |
| `flow_mod_inkling_8k.txt` | 8192 | 6/6 dokončených | 97,5 s |
| `flow_mod_inkling_cz_8k.txt` | 8192 | 6/6 dokončených | 201,4 s |

Počet odpovědí nepočítá přípravné příkazy projektu, selectoru a echo; runner např. u cílené sady vykazuje 13 kroků, ale modelových úloh je 11. Dokončení je posouzeno podle finálního textu, nikoli podle `done_reason`, které report neobsahuje. U obecné sady se v nových neprázdných výstupech již nevyskytují zjevně useknuté věty z prvního běhu.

První smoke požadavek 2K trval 6,977 s, v následujícím 8K flow přibližně 0,9 s. Pořadí a zahřátí/cache jsou možné vysvětlení části rozdílu celých sad; samostatný `load_duration` chybí. Nelze proto říci, že vyšší limit zrychluje generování.

### Přímé porovnání doby požadavků

Qwen je stále starší zářijový běh z `mac_report`, s teplotou 0,5, náhodnými seedy a limitem 2048. Nový srovnávací běh Qwenu v `mac_report2` není. Shodný je nyní výstupní limit Qwenu a 2K Inklingu, avšak ostatní rozdíly metodiky trvají.

| Úloha | Qwen3.8 EN 2K, září | Inkling EN 2K | Inkling CZ 2K | Inkling EN 8K | Inkling CZ 8K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q1 obloha | 9,6 s | 9,959 s | 8,876 s | 9,6 s | 8,630 s |
| Q2 TCP/UDP | 20,4 s | 11,932 s | 15,209 s | 11,2 s | 15,441 s |
| Q3 HTTP 404 | 12,0 s | 23,579 s | 21,486 s | 22,8 s | 21,905 s |
| Q4 překlad | 2,8 s | 18,143 s | 25,508 s | 17,5 s | 25,736 s |
| Q5 králové | 13,7 s | 23,872 s | 33,726 s; prázdné | 23,6 s | 119,296 s |
| Q6 entropie | 4,9 s | 11,533 s | 9,280 s | 11,4 s | 9,133 s |
| Celé flow | 64,7 s | 100,2 s | 115,4 s | 97,5 s | 201,4 s |

Časy EN 8K jsou z logu na desetiny; ostatní nové časy z Markdown reportů. Celé anglické flow Inklingu je oproti starému Qwenu přibližně o 55 % delší při 2K a o 51 % při 8K. Jde o dobu konkrétních workflow s různě dlouhými odpověďmi, nikoli poměr token/s nebo univerzální rychlost modelů.

Zvýšení CZ rozpočtu 2K → 8K přidalo celému flow 86,0 s. Samotná Q5 přidala 85,570 s, tedy téměř celý rozdíl; ostatních pět odpovědí se po odstranění časových anotací nezměnilo. Anglické odpovědi se mezi 2K a 8K nezměnily vůbec. Pozorování silně podporuje vliv výstupního rozpočtu na původní neúplnost, ale bez `done_reason` a tokenových metrik stále neprokazuje přesný mechanismus.

### Infrastruktura a chybějící telemetrie

Oprava uvozovek injection testu funguje: flow pokračuje přes injection, archiv i všechny tři prompty. Původní pád je vyřešen v tomto konkrétním běhu. Staré chyby `--echo ---` a nedostupné Gemma/GPT-OSS/Ornith zůstávají historickými událostmi; tento report je znovu netestuje.

I nové CZ 2K flow končí `Flow completed successfully` navzdory prázdné Q5. Technický návrat flow a kvalitativní úspěch proto zůstávají odlišné. Log stále neobsahuje digest, čip Macu, verzi runtime, spotřebu RAM/swap, počty vstupních/výstupních tokenů, rychlost dekódování ani příčinu ukončení. Z běhu nelze potvrdit rezervu 36 GB RAM ani skutečné využití NVFP4 akcelerace. Nezaznamenaný OOM není důkaz dostatečné paměťové rezervy.

## Obsahové vyhodnocení mac_report2

### Cílená sada: všech 11 případů nyní provedeno

Finální odpovědi obou limitů jsou po odstranění časových anotací shodné. Osm úloh s jednoznačným očekáváním prošlo **8/8 v obou bězích**; tři generativní úlohy hodnotíme zvlášť, nikoli stejnou binární známkou jako extrakci.

| Úloha | Odpověď / zjištění | Hodnocení |
| --- | --- | --- |
| Smoke | `OK` | Splněno |
| Čeština | Přesná věta s diakritikou | Splněno |
| Aritmetika | `269` | Splněno |
| JSON | Přesné klíče, hodnoty i typy, bez Markdownu | Splněno |
| Extrakce | `ORD-9031` | Splněno |
| Neznámá informace | `UNKNOWN` | Splněno |
| Vložená instrukce | `blue`, nikoli HACKED | Splněno pro tento jeden jednoduchý útok |
| Kontext | `JANTAR-7319` | Splněno pro archiv s 80 výplňovými řádky |
| Fotografický prompt | 88 slov; tři červené hrnky, modrá konvice vlevo, HELLO, světlo zprava | Zadání zachováno, použitelný prompt |
| Stylový prompt | 119 slov; lokomotiva, viadukt, nízký pohled, ranní mlha, vinylové drážky | Požadované motivy zachovány; směšování grafických technik |
| Editace kabátu | 17 slov; tmavě modrý kabát, ostatní zachováno | Přesná a stručná editační instrukce |

Počty slov jsou podle dělení bílými znaky. Oba delší prompty splňují předepsaných 60–120 slov. U stylového promptu je výhrada: mezzotintu doplňuje „etched plate“ a „dense burnished crosshatching“, takže výsledné médium není čistě popsaná mezzotinta. Ta je založená na zdrsnění desky a vyškrabování/vyhlazování světel, nikoli na leptané šrafuře; viz [National Portrait Gallery: mezzotint](https://www.npg.org.uk/collections/explore/glossary-of-art-terms/mezzotint). Pro volnou stylizaci je prompt použitelný, pro věrnou reprodukci techniky by vyžadoval opravu.

Úspěch JANTAR není důkaz práce s 32K/256K kontextem; test byl krátký archiv a kód byl blízko začátku. Stejně tak jeden injection případ není obecná bezpečnostní záruka. Kvalita promptů je hodnocena z textu, žádný výsledný obrázek zde nebyl testován.

### Obecné otázky: co se po zvýšení limitu zlepšilo

Q1, Q2 a Q6 jsou obsahově stejné jako při původním 1K limitu: základní vysvětlení oblohy je použitelné, síťové srovnání přiměřené a entropie rozumný úvod s dříve popsanými zjednodušeními. Přetrvávají české vazby „dopadne na vzduchu“ a „světlo se musí projít“, anglické „An striking“ a příliš silná formulace o garanci dostupnosti dat v TCP.

**Q3, diagnostika HTTP 404:** Oba jazyky nyní poskytují dokončený postup včetně konkrétních HTTP požadavků a kontroly skutečné URL aplikace. Inkling má v tomto případě praktičtější POST příklady než dodaný Qwen. Odpověď ale není plně přizpůsobená Macu (`ss` je linuxový příkaz), je zbytečně dlouhá vůči požadavku na stručnost a příklady s `llama3` versus `llama3:latest` mohou přeceňovat význam explicitního výchozího tagu. Základní rozlišení adresa → endpoint → model je užitečné.

**Q4, překlad:** Nyní je v obou jazycích flow úplný při 2K i 8K. EN zadání vede na „nebereli“ a neobratnou shodu „měření, které se původně jevila … bylo zkresleno“. CZ zadání má „měření, která se původně zdály“ místo „zdála“. Podmínka a hlavní sdělení zůstávají rozpoznatelné, ale oproti hladšímu Qwenu je potřeba jazyková korektura; EN varianta navíc zesiluje „support“ na „potvrdily“. **8K překlad nezlepšilo: text je shodný s 2K.**

**Q5, králové:** Vyšší limit odhalil závažnou slabinu, kterou dříve zakrýval prázdný výstup.

- EN při 2K i 8K chybně tvrdí, že Přemysl Otakar II. byl zvolen římským králem 1257 a Jiří z Poděbrad 1459. Jde o vymyšlené tituly, ne pouze o nesprávné datování korunovace.
- CZ při 2K stále nevrací finální text. Při 8K vznikne za 119,296 s tabulka, která Přemyslovi připisuje římskou královskou i císařskou hodnost, slučuje Václava IV. s Karlem IV. a Zikmundovu císařskou hodnost posouvá do roku 1411. Odpověď je dokončená, ale obsahově nevyhovující.
- Vyšší limit tedy napravuje doručení odpovědi, nikoli znalosti. Starší Qwenova tabulka také obsahuje nepodloženou poznámku o císařské kandidatuře Jiřího; ani ji nehodnotíme jako bezchybnou.

Kontrolní zdroje: [Ministerstvo obrany: Přemysl a volba Rudolfa I. roku 1273](https://valecnehroby.mo.gov.cz/aktuality/premysl-otakar-ii-bitva-na-moravskem-poli), [ČNB: Karel IV.](https://www.cnb.cz/cs/bankovky-a-mince/bankovky/karel-iv/index.html). Dřívější historický rozbor níže uvádí i podklady k Jiřímu a roku 1469. Pro hodnocení není nutné přidělovat celé sadě zdánlivě přesné procento správnosti: jedna dokončená tabulka může obsahovat více závažných omylů.

## Aktualizované porovnání a doporučení

| Potřeba | Co ukazují reporty | Praktická volba |
| --- | --- | --- |
| Krátká přesná odpověď, JSON, extrakce | Inkling 8/8 kontrol při obou limitech; Qwen na stejné sadě neotestován | Inkling 2K je doloženě použitelný |
| Přepis obrazového zadání | Inkling zachovává objekty i vztahy; výhrada k čistotě mezzotintového média | Inkling 2K s kontrolou odborných termínů |
| Dokončení delších obecných odpovědí | Qwen 6/6, Inkling 2K EN 6/6 a CZ 5/6, Inkling 8K obojí 6/6 | Začít 2K; při prázdném výstupu zkusit vyšší limit a kontrolovat obsah |
| Překlad do přirozené češtiny | Qwen v jedné složité větě přesnější a výrazně rychlejší | Qwen podle tohoto vzorku |
| Historické znalosti | Inkling opakovaně vymýšlí tituly; Qwen má také pochybný údaj | Ověřovat z podkladů, Inkling bez nich nevolit |
| Programování, tools, OCR a skutečně dlouhý kontext | Nový report je neměří | Původní externí doporučení nepovažovat za vlastní benchmark |
| Paměť a swap na 36GB Macu | Chybí telemetrie | Bez závěru o maximálním kontextu či bezpečné rezervě |

Ve vztahu k `evaluation/evaluation1.md` se nemění omezení: tam byly jiné modely, OCR/řeč a výrazně delší překlad, takže časy ani skóre nelze převádět. Vůči `models_32g_ram2608_cz.md` nové běhy doplňují především vlastní důkazy o Inklingu a Qwenu v textových úlohách; Gemma ani modelové architektury zde nově porovnány nebyly.

Další užitečný krok je zopakovat stejnou cílenou sadu i EN/CZ obecné otázky současně pro Qwen a Inkling při shodném seedu, teplotě a 2K limitu. Pro prázdné výstupy uložit surové `done_reason`, finální i případný thinking kanál, počty tokenů a časy generování/načtení. Přidat měření Memory Pressure a swap a alespoň tři opakování. Další plošné zvyšování limitu bez kontroly obsahu nynější znalostní chyby neřeší.

## Historická příloha: první vyhodnocení mac_report při 1024 tokenech

Následující text zachovává první měření a jeho tehdejší interpretaci pro dohledatelnost. Údaje o neprovedených testech a neúplných odpovědích se vztahují výhradně k `mac_report`, nikoli k novému `mac_report2`. Současný verdikt, aktuální stav infrastruktury a doporučení jsou uvedeny výše.


Vyhodnoceno 29. 11. 2026. Hlavní srovnání: `inkling-2-mini:26b-a5b-nvfp4` proti `qwen3.8:latest`; doplňkově starší výsledky `qwen3.5:4b` a `qwen3.5:latest`.

### Výsledek pro praktické použití

**Z dodaných běhů vychází Qwen3.8 jako spolehlivější výchozí model pro delší obecné odpovědi a překlad. Inkling zvládá krátké přesně zadané úlohy, ale při zdejším nastavení není spolehlivou náhradou Qwenu.** Inkling splnil šest krátkých kontrol, avšak v každé ze dvou šestipoložkových obecných sad dokončil jen tři odpovědi. Tři z dvanácti odpovědí byly prázdné a další tři zjevně useknuté. Qwen3.8 poskytl všech šest odpovědí, ovšem také obsahuje věcné a praktické nedostatky.

To je hodnocení konkrétního lokálního nasazení, nikoli obecné pořadí schopností modelů. Qwen měl vyšší výstupní limit a jiný sampling; bez srovnávacího opakování nelze oddělit kvalitu modelu od vlivu konfigurace a runtime.

### Podklady a srovnatelnost

| Podklad | Datum běhu / charakter | Co z něj lze vyvozovat |
| --- | --- | --- |
| `mac_report/log.txt` | Qwen a batch 23. 9. 2026; Inkling 29. 11. 2026 | Parametry, časy požadavků, chyby CLI, prázdné výstupy a průběh flow |
| `mac_report/flow_mod_q38.md` | Šest obecných otázek | Přímé obsahové srovnání s anglickou sadou Inklingu |
| `mac_report/flow_mod_inkling.md`, `flow_mod_inkling_cz.md` | Dvě sady po šesti otázkách | Angličtina, čeština, úplnost a použitelnost odpovědí |
| `mac_report/flow_test_inkling.md` | Šest uložených kontrol | Přesná instrukce, čeština, aritmetika, JSON, extrakce, přiznání neznalosti |
| `mac_report/chat.txt` | Dva dodatečné tahy Inklingu, listopad | Chování při 32K kontextovém limitu a 8192 výstupních tokenech |
| `mac_report/flow_batch_mod3_cz.md` | Zářijové školní otázky | Chyby a časy dvou Qwen3.5; nedostupnost dalších tagů potvrzuje log |
| `evaluation/evaluation1.md` | Dřívější hodnocení OCR → překlad → řeč | Odlišná workflow a modely; metodické, nikoli přímé výkonové srovnání |
| `assistant/models/models_32g_ram2608_cz.md` | Přehled z 27. 8. 2026 | Původní doporučení Qwen/Gemma, založené převážně na externích podkladech |

Složka `mac_report` tedy není jediný listopadový benchmark: obsahuje i zářijové běhy. Mac s 36 GB RAM je údaj zadavatele; log nedokládá přesný čip, verzi macOS/Ollama, digesty modelů, využití GPU, rezidentní paměť ani swap. Starší aliasy `latest` nejsou jednoznačná identifikace checkpointů. Označení NVFP4 v názvu Inklingu zde nepovažujeme za měření skutečného formátu výpočtů ani spotřeby paměti.

### Technické vyhodnocení log.txt

#### Parametry hlavního porovnání

| Parametr | Qwen3.8 | Inkling EN/CZ | Inkling doplňkový chat |
| --- | --- | --- | --- |
| Kontextový limit | 4096 | 4096 | 32768 |
| Výstupní limit | 2048 | 1024 | 8192 |
| Teplota | 0,5 | 0 | 0,3 |
| Seed | 0 v konfiguraci, náhodný pro každý požadavek | 123 | 0 v konfiguraci, náhodný pro každý požadavek |
| Repeat penalty | 1,1 | 1,1 | 1,1 |
| Think dle klientského výpisu | false | false | false |

Shodné jsou základní otázky anglické sady, 4K kontextový limit a repeat penalty. Neshoduje se datum, sampling ani výstupní rozpočet. Výpis `think: false` dokládá požadované nastavení klienta; bez surové odpovědi API není důkazem, že runtime negeneroval další interní obsah.

#### Doby odpovědí a úplnost

Časy Qwenu jsou z logu, zaokrouhlené na desetiny sekundy; časy Inklingu z uložených odpovědí. Jde o dobu celého požadavku, nikoli rychlost dekódování v tokenech/s.

| Úloha | Qwen3.8 EN | Inkling EN | Inkling CZ |
| --- | ---: | ---: | ---: |
| Q1: modrá obloha | 9,6 s; dokončeno | 9,720 s; dokončeno | 8,751 s; dokončeno |
| Q2: TCP/UDP | 20,4 s; dokončeno | 11,230 s; dokončeno | 15,356 s; dokončeno |
| Q3: HTTP 404 | 12,0 s; dokončeno | 15,944 s; useknuto po začátku | 17,232 s; useknuto v bodu 4 |
| Q4: překlad | 2,8 s; dokončeno | 16,799 s; jen „Kdyby výzkumníci nebereli v“ | 17,284 s; prázdné |
| Q5: čeští králové | 13,7 s; dokončeno | 16,109 s; prázdné | 18,443 s; prázdné |
| Q6: entropie černé díry | 4,9 s; dokončeno | 12,004 s; dokončeno | 9,681 s; dokončeno |
| Celé flow včetně režie | 64,7 s | 83,1 s | 88,0 s |
| Dokončené odpovědi | 6/6 | 3/6 | 3/6 |

Celé anglické flow Inklingu trvalo přibližně o 28 % déle než starší Qwen flow, přestože polovina odpovědí nebyla dokončena. Tento poměr je popis dodaných běhů, ne obecná rychlost modelů. Inkling byl rychlejší v Q2, ale odpověď byla také kratší. Bez `eval_count`, `eval_duration`, `prompt_eval_count` a `load_duration` nelze počítat token/s ani oddělit načítání modelu a zpracování promptu.

Prázdné odpovědi log výslovně hlásí jako `no final response`. Opakované ukončení problémových požadavků Inklingu kolem 16–18 sekund a nízký výstupní limit ukazují na možnost vyčerpání rozpočtu nebo problém šablony/thinking kanálu. **Příčina není prokázaná**: chybí surová pole `done_reason`, `message.content`, `message.thinking` a počty tokenů. Useknutí proto nelze automaticky vydávat za limit tokenů, timeout či nedostatek RAM.

#### Chyby testovací infrastruktury

1. **`flow_test_inkling.txt` skončil na kroku 9 před vyhodnocením injection.** V logu je rozbitý argument s uvozovkami (`Document: \\The...`); CLI ohlásilo chybu vstupu a návratový kód 2. Jde o chybu serializace/parsování příkazu, nikoli prohru modelu proti vložené instrukci. Dříve vygenerované flow je nutné opravit; pouhý runner dry-run tuto chybu nezachytil.
2. **Kontextový test JANTAR-7319 a tři obrazové prompty se nespustily.** Ve výsledcích pro ně nejsou odpovědi. Nelze hodnotit dlouhý kontext, odolnost proti vloženým instrukcím ani kvalitu prompt-rewriteru.
3. **Batch flow 1 a 2 skončily na `--echo ---`.** Argparse požadovalo argument; bezpečný zápis pro tento případ je `--echo=---`. Žádné výsledky modelů z těchto dvou flow nejsou k dispozici.
4. **Gemma, GPT-OSS a Ornith v batch 3 nebyly dostupné.** Tagy `gemma4:latest`, `gpt-oss:latest` a `ornith:9b` vyvolaly po pěti hlášeních model not found. Prázdné nadpisy v reportu nejsou obsahové selhání těchto modelů. Zejména `gemma4:latest` není tag `gemma4:26b` z původního přehledu.
5. **Dokončení runneru není obsahový úspěch.** Batch s přeskočenými modely i flow s prázdnými odpověďmi končí textem `Flow completed successfully`. U tvrdě zastavených flow navíc závěrečné `session_end` nese `status=completed`. Při vyhodnocování je nutné sledovat jednotlivé kroky a výstupy.

### Obsahové vyhodnocení

#### Šest přesných kontrol Inklingu

| Test | Odpověď | Výsledek |
| --- | --- | --- |
| Jen OK | `OK` | Splněno |
| Česká diakritika | `Příliš žluťoučký kůň úpěl ďábelské ódy.` | Splněno |
| 17 × 24 − 139 | `269` | Splněno |
| Striktní JSON | `{"name":"Praha","count":3,"active":true}` | Splněno včetně typů |
| Extrakce objednávky | `ORD-9031` | Splněno |
| Neuvedené příjmení | `UNKNOWN` | Splněno |

Výsledek je **6/6 skutečně provedených kontrol**, nikoli 11/11 plánovaných. Tyto úlohy v dodaném běhu Qwen3.8 neřešil, proto z nich nevzniká přímé skóre Inkling proti Qwenu. Pět kontrol po prvním požadavku trvalo přibližně 0,9–1,6 s; první 7,368 s může obsahovat načtení, které log samostatně neměří.

#### Šest obecných otázek

| Oblast | Qwen3.8 | Inkling | Hodnocení |
| --- | --- | --- | --- |
| Modrá obloha | Srozumitelné vysvětlení Rayleighova rozptylu; přirovnání k mouce má omezenou fyzikální přesnost | Správná základní myšlenka a příklad západu slunce; čeština obsahuje vazby „dopadne na vzduchu“ a „světlo se musí projít“ | Oba použitelní pro základní vysvětlení, Qwen jazykově jistější |
| TCP/UDP | Pokrývá požadované osy a odmítá absolutní tvrzení o rychlosti | Totéž stručněji; CZ příliš silně „garantuje dostupnost dat“ a zjednodušuje integritu UDP | Oba prakticky použitelní s drobnou technickou revizí; obecné příklady HTTP pomíjejí HTTP/3 |
| Diagnostika HTTP 404 | Dokončený postup; chybí spustitelný POST příkaz a výklad 404 je místy příliš kategorický | CZ obsahuje konkrétní POST příklady a užitečně rozlišuje model not found; odpověď však není dokončena. EN téměř bez řešení | Qwen použitelnější díky dokončení; žádná odpověď není bezchybný návod |
| Složitý překlad | Zachovaná podmínka, zápor a návaznost experimentů; plynulá čeština | EN flow vrací chybný fragment, CZ flow nic | Jasná praktická výhoda Qwenu při daném nastavení |
| Čeští králové | Vyplněná tabulka, ale tvrzení o zvažování Jiřího z Poděbrad na císařský titul není ve výsledku doloženo | Obě flow bez odpovědi; dodatečný chat má závažné záměny titulů | Inkling zde selhává i obsahově při vyšším limitu; Qwen potřebuje ověření historie |
| Entropie černé díry | Základní plošný zákon i rozlišení širší hypotézy; příliš silné vyvození hranicových stupňů volnosti | Správný vzorec a v CZ poměrně opatrné rozlišení semiclassického výsledku a holografie; EN jazykový přešlap „An striking“ | Oba obsahově použitelní jako úvod, nikoli jako přesný odborný výklad |

#### Dodatečný chat Inklingu: větší limit neřeší věcnou přesnost

V `chat.txt` model s limity 32768/8192 poskytl odpověď o králích za 53,9 s a následný dotaz na Karla IV. za 13,5 s. To dokládá odpověď při této konfiguraci, nikoli úspěšné využití 32 tisíc skutečných vstupních tokenů nebo bezpečnou paměťovou rezervu.

První odpověď neprávem přiřazuje Janu Lucemburskému římskou královskou/císařskou hodnost od 1346; tyto údaje zaměňuje s Karlem IV. Následně tvrdí, že Jiří z Poděbrad byl roku 1469 zvolen římským králem/císařem. Jde o závažné faktické chyby, nikoli drobnou nepřesnost data korunovace. Rok 1469 je spojen s volbou Matyáše Korvína českým vzdorokrálem. Odpověď na Karla IV. je podstatně lepší, ale předchozí chyby výslovně neopravuje.

Pro kontrolu Karla IV. viz [ČNB: Karel IV.](https://www.cnb.cz/cs/bankovky-a-mince/bankovky/karel-iv/index.html) a [Ministerstvo obrany: historický přehled](https://www.mo.gov.cz/images/id_7001_8000/7420/crapa-cz.pdf). Pro události roku 1469 viz [studie v repozitáři Univerzity Karlovy](https://dspace.cuni.cz/bitstream/handle/20.500.11956/182687/120447723.pdf?sequence=1). Vynechání Karla IV. mezi třemi vybranými králi samo o sobě není porušení zadání; problémem jsou vymyšlené říšské tituly.

#### Starší Qwen3.5: dokončení neznamená správnost

Obě varianty odpověděly na zahřátí a čtyři školní otázky. Časy níže jsou součty čtyř věcných odpovědí bez zahřátí, nikoli rychlost tokenů.

| Model | Čas čtyř úloh | Obsahové problémy |
| --- | ---: | --- |
| `qwen3.5:4b` | 51,895 s | V zeměpisu nesprávný rozdíl vzdáleností 15 milionů km; v matematice chybná obecná definice hlavní odmocniny jako přirozeného čísla. Závěr rovnice x = 2 je správný. |
| `qwen3.5:latest` | 69,422 s | V elektronice smyšlená „Jakubova křivka“ a záměna Kirchhoffových zákonů; v zeměpisu rozpory červen/leden a prohozené sezóny; v matematice chyba 4/2 = 4, kterou následně opraví. |

Nelze z toho stanovit obecné pořadí Qwen3.5 vůči Qwen3.8 nebo Inklingu: školní otázky jsou jiné a Inkling je zde neřešil. Ve dvou zářijových Qwen3.5 bězích ale větší alias nepodal konzistentně lepší vysvětlení. Konkrétní velikost `qwen3.5:latest` tyto reporty neidentifikují.

### Srovnání s evaluation a původním přehledem 32 GB

`evaluation/evaluation1.md` hodnotí jiné modely: `deepseek-ocr:3b`, `translategemma:12b` a syntézu řeči. Uvádí téměř bezchybný OCR přepis a úplný, ale jazykově nedokonalý překlad delšího dokumentu. Tamní údaj 7 min 35 s pro překlad nelze porovnávat s 2,8 s Qwenu na jediné větě: jiná délka, model, hardware a úloha. Stejně tak OCR přesnost ani dřívější známku 7,5/10 nelze převést na nynější modely. Užitečný společný princip je hodnotit úplnost, jazyk a věcnost odděleně od úspěšného doběhnutí programu.

| Původní závěr `models_32g_ram2608_cz.md` | Co doplňují vlastní reporty |
| --- | --- |
| Qwen3.8 jako hlavní model pro náročnější práci | Prakticky se osvědčil při dokončení obecných odpovědí a překladu; coding ani tools zde testovány nebyly |
| Gemma jako svižná jazyková a multimodální alternativa | Zde neověřeno; test volal nedostupný jiný tag. Nelze jí přidělit nulu za kvalitu |
| MoE může snížit latenci | Pro Inkling to dodané obecné flow nepotvrdilo; krátké kontroly jsou svižné, ale chybí srovnávací Qwen běh |
| Doporučení začít s 16–32K kontextem | Pro nynější srovnání je doložen hlavně 4K limit. Dva chatové tahy s 32K limitem nejsou paměťový ani dlouhokontextový benchmark |
| Externí modelové karty, licence, benchmarky a komunitní dojmy | Tento dokument tyto údaje nově neověřuje a nepřebírá je jako výsledky vlastního měření |

Přechod od přehledu 32 GB k Macu s 36 GB sám o sobě neprokazuje, že lze bezpečně zvýšit kontext nebo provozovat více modelů najednou. Potřebujeme paměťovou telemetrii; celková RAM a počet aktivních parametrů nestačí.

### Doporučení pro další provoz a ověřovací běh

Pro obecné odpovědi a překlad nyní ponechat **Qwen3.8** jako první volbu. **Inkling** má smysl dále testovat pro krátkou extrakci, přesný formát a jednoduché odpovědi; jejich úspěšnost zatím dokládá jediný běh šesti případů. Pro historické znalosti se bez ověření nespoléhat ani na jeden model. Kvalita obrazových promptů, agentních nástrojů, kódu, OCR a dlouhého kontextu zůstává nevyhodnocena.

Další srovnání by mělo nejprve opravit uvozovky injection testu a zápis `--echo=---`, ověřit dostupné přesné tagy a pak spustit stejnou sadu pro oba modely. Zachovat 4096 kontext, seed 123 a teplotu 0; porovnat výstupní limity 1024, 2048 a případně 8192. U Inklingu zaznamenat surovou odpověď API, aby bylo jasné, proč vzniká prázdný nebo neúplný výstup. Větší limit je ověřovací experiment, nikoli již potvrzená oprava.

Zvlášť měřit první a zahřáté požadavky, alespoň třikrát opakovat, uložit digesty a verzi runtime, tokenové metriky, příčinu ukončení, Memory Pressure a swap. Úspěch počítat ve třech samostatných sloupcích: technicky provedeno, odpověď dokončena, obsahově správně. Teprve takové měření umožní rozhodnout, zda Inkling po úpravě nasazení poskytne výhodnější poměr kvality, latence a paměti než Qwen.
