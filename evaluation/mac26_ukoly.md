# James Cowork na Macu 36 GB – offline nástěnka úkolů

23. prosince 2026 · James v0.3.9 · [Zadání](../james_reporty/ukoly_bak/muse_ukoly/src_ukoly.txt)

**Na samostatné dokončení úlohy bych tentokrát vybral Muse Glimmer.** Dokončil práci o 58 sekund dřív než Qwen a jako jediný doložil hlavní scénář v reálném prohlížeči včetně obnovení stránky. **Pro další vývoj má výhodu Qwen.** Zanechal spustitelné regresní testy a dokončil práci s rezervou 12 kroků. Inkling ve druhém pokusu vytvořil vlastní funkční jádro. Ztratil čas při kontrole vzhledu a nedodal závěrečnou odpověď. První pokus převzal od Muse, proto ho do pořadí nezapočítávám.

## Výsledky hlavního běhu

| Model | Výsledek | Čas | Kroky z 32 | Volání nástrojů | Největší zaznamenaný vstup v tokenech |
|---|---|---:|---:|---:|---:|
| [Muse Glimmer 1.5 30B](../james_reporty/ukoly_bak/muse_ukoly/log.txt#L696) | Dokončil vlastní řešení | 6:26 | 32 | 35 | 22 055 |
| [Qwen 3.8 27B MLX](../james_reporty/ukoly_bak/qwenn_ukoly/log.txt#L967) | Dokončil vlastní řešení | 7:24 | 20 | 22 | 23 501 |
| [Inkling 2 Mini 26B, čistý pokus](../james_reporty/ukoly_bak/inkl_ukoly2/log.txt#L948) | Vlastní aplikace, bez závěrečné odpovědi | 9:07 | 32 | 33 | 28 998 |
| [Inkling 2 Mini 26B, první pokus](../james_reporty/ukoly_bak/inkl_ukoly/log.txt#L1326) | Vyčerpal limit bez odpovědi | 6:15 | 32 | 36 | 35 614 |

Časy jsou zaokrouhlené podle souhrnů James. Nezahrnují následnou kontrolu ani doplňující dotazy. U obou pokusů Inklingu jde o dobu do zastavení. Jeden krok může obsahovat více nástrojů. Kontrola Muse trvala dalších 37 sekund. U Qwenu dochovaný log končí během kontroly.

Všichni dostali shodné zadání a pokyn „naprogramuj podle zadání src_ukoly.txt“. Profil Coding session 64 ve skutečnosti používal okno 262 144 tokenů, výstupní limit 32 768, teplotu 0,3, seed 42 a think medium. Maximum vstupu je nejvyšší hodnota input_tokens jedné odpovědi před prvním souhrnem. Nejde o součet spotřeby. Žádný běh se nepřiblížil limitu 256K. Přínos většího okna ani instrukcí extended proti compact tento experiment neizoluje.

## Co rozhodlo

### Muse – nejsilnější ověření funkčnosti

- V [logu scénáře](../james_reporty/ukoly_bak/muse_ukoly/log.txt#L644) jsou dva stejně pojmenované úkoly `<b>čaj</b>` uložené jako doslovný text. Po dokončení druhého a obnovení stránky zůstal filtr Hotové. Po návratu do Vše byly dva úkoly, jeden aktivní. Smazání hotového ponechalo jeden aktivní úkol.
- Rozpoznal, že první mobilní snímek zachycoval výřez z okna širokého 500 px. Přes emulaci Chrome ověřil [skutečnou šířku 390 px](../james_reporty/ukoly_bak/muse_ukoly/log.txt#L618). Toto měření samo o sobě nedokládá chování dlouhého názvu.
- Po selhání testu opravil kontrolu zastaralého odkazu na objekt po obnově dat. V [TESTY.md](../james_reporty/ukoly_bak/muse_ukoly/ukoly/TESTY.md) oddělil automatické kontroly od ručních, včetně fyzického Enteru.
- Slabina pro další práci je [smazání testovacích skriptů](../james_reporty/ukoly_bak/muse_ukoly/log.txt#L660). Při změně aplikace nelze celý scénář přímo zopakovat. Závěrečnou odpověď stihl až v posledním kroku.

### Qwen – nejlepší podklady pro další úpravy

- [Výpis při startu](../james_reporty/ukoly_bak/qwenn_ukoly/log.txt#L59) obsahuje jen zadání, log a .DS_Store. Qwen napsal vlastní aplikaci a [test.js](../james_reporty/ukoly_bak/qwenn_ukoly/ukoly/test.js). Při mém opakování prošlo všech 18 kontrol. Z kořene projektu je lze spustit příkazem `node james_reporty/qwenn_ukoly/ukoly/test.js`.
- Na rozdíl od Muse kontroloval i naplněný seznam s dlouhým názvem. Když ze snímku nebylo jasné přeškrtnutí dokončeného úkolu, [ověřil vypočtený styl](../james_reporty/ukoly_bak/qwenn_ukoly/log.txt#L815). To je přesnější než odhad z obrázku.
- Test obnovy používá simulované úložiště. Klikání, Enter a skutečný reload ponechal k ruční kontrole, což zadání dovolovalo. V návodu nepřesně uvádí, že při smazání počítadlo klesne. Při smazání hotového se počet aktivních nemění. Jeho test to kontroluje správně.
- Proti Muse spotřeboval o 13 volání nástrojů méně. Čas byl přesto asi o 15 % delší.

### Inkling, první pokus – zajímavá diagnostika, neplatný pokus pro porovnání tvorby kódu

[Řádek 675](../james_reporty/ukoly_bak/inkl_ukoly/log.txt#L675) přímo zachycuje převzetí řešení z dostupného adresáře předchozího běhu.

```sh
mkdir -p ukoly && cp muse_ukoly/ukoly/index.html muse_ukoly/ukoly/style.css muse_ukoly/ukoly/app.js ukoly/
```

U všech tří souborů jsem ověřil shodné SHA-256 s Muse. Zadání opětovné použití nezakazovalo, ale Inkling měl jinou výchozí pozici. Funkčnost převzaté aplikace proto nepočítám jako samostatný programátorský výsledek.

Inkling vytvořil vlastní [verify_ukoly.js](../james_reporty/ukoly_bak/inkl_ukoly/verify_ukoly.js) a pokusil se přes Chrome DevTools Protocol nasimulovat i Enter. Při hledání prvku narazil na [chybu querySelector](../james_reporty/ukoly_bak/inkl_ukoly/log.txt#L1213). Pokračoval v diagnostice až do limitu bez závěrečné odpovědi. Pozdější session_end s příznakem completed znamená ukončení relace. Samotná úloha má stav failed.

### Inkling, druhý pokus – vlastní řešení, nedokončené ověření

[Výchozí složka](../james_reporty/ukoly_bak/inkl_ukoly2/log.txt#L18) obsahovala jen zadání, log a .DS_Store. Inkling sám zapsal HTML, CSS a JavaScript. **Tento běh stále používal 32 kroků.** Není to test zvýšeného limitu 64.

- Do kroku 6 vytvořil aplikaci. V kroku 8 po opravě relativní cesty v příkazu Node.js [prošly testy logiky](../james_reporty/ukoly_bak/inkl_ukoly2/log.txt#L296). V kroku 10 ověřil nadpis v DOM.
- Z kroků 11 až 28 připadlo sedm na snímky, osm na jejich inspekci a tři na změny CSS. Samotné snímky a inspekce tedy zabraly 15 z 32 kroků (47 %). Log nedokládá skutečnou šířku mobilního viewportu ani celý interaktivní scénář.
- V [posledním kroku](../james_reporty/ukoly_bak/inkl_ukoly2/log.txt#L943) přidal obnovení fokusu po změně stavu či smazání. To je užitečné pro klávesnici. Pokud po změně stavu úkol zmizí z aktivního filtru, kód nenajde původní řádek a náhradní fokus nevybere. Závěrečný patch už agent neověřil.
- Nad [finálním app.js](../james_reporty/ukoly_bak/inkl_ukoly2/ukoly/app.js) jsem v Node.js ověřil syntaxi, prázdný vstup, ořez, doslovný text, duplicity, filtr, počítání, obnovu dat přes JSON, návrat do aktivních a smazání. Kontroly prošly. Jde o test jádra bez prohlížeče. Inkling ukládá úkoly, ale po obnovení vždy nastaví filtr Vše. Zadání výslovně nevyžadovalo zachovat vybraný filtr.

**Doporučení pro další pokus.** Upravené rozšířené instrukce vedou agenta k časnému ověření hlavního scénáře, měření viewportu před úpravou CSS a změně metody po jednom neprůkazném opakování. Pro změření účinku nejdřív zopakovat 32 kroků se stejnou konfigurací, až potom zkusit 64. Samotné zvýšení limitu může prodloužit opakování snímků.

## Nezávislá kontrola původních tří běhů a doporučení

Stejnou sadou kontrol v Node.js jsem nad všemi třemi kopiemi ověřil odmítnutí mezer, ořez názvu, doslovné uchování HTML, odlišná ID, dokončení druhého duplikátu, filtr, uložení a obnovu dat i filtru, opětovnou aktivaci a smazání. Vše prošlo. Použil jsem simulované úložiště. Hodnocení prohlížeče vychází z původních logů. V obou implementacích se při přepnutí stavu přestaví celý seznam, takže bych při dalším testu sledoval, kam se po akci přesune fokus klávesnice.

1. **Oddělovat projekty jako při druhém pokusu Inklingu.** Pro každý běh připravit jen zadání, výsledky a logy předchozích modelů archivovat mimo dostupný projekt. U Qwenu už oddělení fungovalo.
2. **Rezervovat závěr pro odpověď.** Při zbývajících třech krocích má agent vyhodnotit, co už prokázal, a u nedokončené kontroly uvést ruční postup. Muse se těsně vešel, Inkling tuto možnost propásl.
3. **Spojit přednosti obou řešení.** Ukládat krátký opakovatelný test jako Qwen a ověřit kritickou cestu v prohlížeči jako Muse. Do logu přidat názvy skutečně načtených promptů, aby šlo při dalším měření porovnat compact a extended.
