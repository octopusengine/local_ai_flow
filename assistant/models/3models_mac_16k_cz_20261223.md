# Tři modely na Macu — 23. 12. 2026

Pro výchozí český chat bych zvolil **Qwen3.8 MLX**. Vrátil všech deset odpovědí v nejkratším souhrnném čase. Pro překlad této věty vyšel nejlépe **Muse**. **Inkling** byl nejstručnější a rychle zvládl poslední čtyři školní otázky. U historie žádný model neposkytl spolehlivou odpověď.

## Podmínky

[Flow 3models](../../flows/flow_test_3models_mac_16k_cz.txt) postupně spustil `qwen3.8:27b-mlx`, [Muse](muse-glimmer-1.5.md) a [Inkling](inkling-2-mini.md). Všech 33 požadavků v logu má num_ctx 16 384, num_predict 2048, teplotu 0, seed 42, repeat_penalty 1,1 a think=false. Celý běh trval 504,4 s. Součty níže vynechávají Q0 a režii runneru.

| Doba požadavku v sekundách | Qwen MLX | Muse | Inkling |
|---|---:|---:|---:|
| Q0 · Zahřátí | 4,737 | 5,985 | 5,378 |
| Q1 · Modrá obloha | 5,074 | 6,775 | 7,983 |
| Q2 · TCP a UDP | 26,239 | 36,485 | 14,435 |
| Q3 · HTTP 404 | 6,609 | 14,673 | 20,871 |
| Q4 · Překlad | 1,822 | 5,753 | 23,963 |
| Q5 · Čeští králové | 16,401 | 18,895 | 30,935 (prázdné) |
| Q6 · Entropie | 4,789 | 7,341 | 8,775 |
| Q7 · Rostliny | 18,143 | 29,343 | 11,153 |
| Q8 · Rezistory | 27,824 | 20,935 | 13,512 |
| Q9 · Roční období | 12,939 | 23,008 | 14,381 |
| Q10 · Odmocniny | 24,481 | 16,267 | 14,006 |
| Q1–Q10 včetně čekání na prázdný výstup | 144,321 | 179,475 | 160,014 |
| Medián Q1–Q10 | 14,670 | 17,581 | 14,194 |
| Devět společných odpovědí | 127,920 | 160,580 | 129,079 |
| Q7–Q10 | 83,387 | 89,553 | 53,052 |

Na devíti společných otázkách dělí Qwen a Inkling jen 1,159 s. Inkling zvítězil časem na Q2, Q7, Q8 a Q10. Qwen na Q1, Q3, Q4, Q6 a Q9. Odpovědi měly různou délku. Čas požadavku proto nevypovídá přímo o rychlosti generování tokenů. Jediný běh v pevném pořadí nestačí k prokázání stabilního náskoku.

## Obsah odpovědí

- **Q1 a Q2.** Inkling přímo spojuje rozptyl s vlnovou délkou a jasně vysvětluje, proč UDP nemusí být vždy rychlejší. Muse u oblohy zaměňuje rozptyl za odraz. Qwen používá matoucí přirovnání „světlo se rozezní“.
- **Q3.** Qwen dal krátký postup. Muse doplnil ukázku v Pythonu. Inkling nejpřehledněji oddělil chybnou adresu, cestu API a chybějící model. Příkazy jsem nespouštěl.
- **Q4.** Muse zachoval podmínku i míru jistoty. Qwen převedl „would eventually support“ na „nakonec potvrdily“. Inkling zachoval význam, ale napsal „měření, která se původně zdály“ místo „zdála“.
- **Q5.** Qwen připsal Václavu II. císařskou korunu roku 1300. Tehdy získal [polskou korunu](https://regiony.rozhlas.cz/prof-phdr-josef-zemlicka-drsc-historik-7422520). Muse spojil [Zlatou bulu sicilskou z roku 1212](https://www.nacr.cz/wp-content/uploads/2020/10/labyrint-ZBS.pdf#page=2) se [Zlatou bulou Karla IV. z roku 1356](https://karel700.cuni.cz/KAREL-43.html). Inkling po 30,935 s nevrátil finální text. Krok 36 vynechal zápis do databáze. Příčinu log neurčuje.
- **Q6.** Všichni rozlišili plochu a objem. Inkling přidal vzorec a výslovně odlišil výsledek od širší hypotézy. Qwen použil chybné výrazy „odchylna“ a „dálejší“.
- **Q7.** Všichni vysvětlili souběh fotosyntézy a dýchání. Muse dobře vysvětlil, proč samotná čistá bilance kyslíku nestačí.
- **Q8.** Všichni správně získali 40 mA, 4 V a 8 V v sérii a 180 mA paralelně. Oproti [prvnímu běhu](muse_inkling_mac_16k_20261223_cz.md) Muse tentokrát správně vypočetl i 0,16 W a 0,32 W. Jeden správný výsledek neprokazuje opakovatelnost.
- **Q9 a Q10.** Všichni správně určili australskou zimu, lednové přísluní i jediné řešení x = 2. Inkling zakončil výpočet nespisovným „Jediný řešení“.

Podkladem jsou odpovědi z flow_test_3models_mac_16k_cz.md (zdrojový report v této kopii chybí) a místní log z běhu 12:36–12:44. Sada neměří úpravy kódu, používání nástrojů ani práci s dlouhými vstupy.

## Parametry modelů a odhad rychlosti na Macu

Rychlost počítáme jako počet viditelných výstupních tokenů dělený součtem časů celých požadavků bez zahřívacího Q0. Zahrnuje čekání i zpracování vstupu. Pro čistou rychlost generování by bylo třeba zaznamenat [metriky Ollamy](https://docs.ollama.com/api/usage) a počítat `eval_count × 10⁹ / eval_duration`. Tyto hodnoty v logu chybí.

Text odpovědí bez nadpisů otázek a časových značek jsme přepočítali pomocí tokenizerů [Qwen](https://huggingface.co/Qwen/Qwen3.8-27B/blob/main/tokenizer.json) a [Inkling](https://huggingface.co/thinkingmachines/Inkling-2-Mini/blob/main/tokenizer.json) bez přidávání speciálních tokenů. Pro kontrolu jsme u Muse použili i trojčlenku. Na 16 155 znaků připadá podle Qwenu 16 155 × 7 409 / 19 473 ≈ 6 147 tokenů a podle Inklingu 16 155 × 3 955 / 10 227 ≈ 6 247 tokenů. Průměr obou odhadů dává přibližně 6 197 / 179,475 ≈ **34,5 tokenu/s**. Rozpětí 34,2–34,8 vyjadřuje rozdíl obou přepočtů, skutečný počet závisí na slovníku.

Pro hlavní tabulku jsme použili přesnější přepočet přes [tokenizer Muse MLX 4bit](https://huggingface.co/mlx-community/Muse-Glimmer-1.5-30B-MLX-4bit/blob/main/tokenizer.json). Ten napočítal 5 661 tokenů, tedy 31,5 tokenu/s. Trojčlenka tak výsledek nadhodnotila přibližně o 9,5 %.

Pro srovnání stejných otázek je vhodnější poslední řádek. Vynechává Q5 u všech modelů a používá přepočty z těchto devíti úloh. V celé sadě se u Inklingu započítává i 30,935 s bez finální odpovědi. Velikosti balíčků jsou orientační údaje katalogu Ollama, spotřebu RAM jsme neměřili.

| Parametr | [Qwen3.8 MLX](https://ollama.com/library/qwen3.8) | [Muse Glimmer](https://ollama.com/library/muse-glimmer-1.5) | [Inkling 2 Mini](https://ollama.com/library/inkling-2-mini) |
|---|---:|---:|---:|
| Tag v testu | `qwen3.8:27b-mlx` | `muse-glimmer-1.5:30b` | `inkling-2-mini:26b-a5b-nvfp4` |
| Parametry modelu | 27 mld. | 30 mld. | 26,4 mld., aktivních 5,4 mld. |
| Velikost balíčku | ≈ 19 GB | ≈ 19 GB | ≈ 20 GB |
| Maximální kontext | 256K | 1M | 1M |
| Kontext v testu (num_ctx) | 16 384 | 16 384 | 16 384 |
| Limit výstupu (num_predict) | 2 048 | 2 048 | 2 048 |
| Teplota | 0 | 0 | 0 |
| Seed | 42 | 42 | 42 |
| repeat_penalty | 1,1 | 1,1 | 1,1 |
| think | false | false | false |
| Neprázdné odpovědi | 10/10 | 10/10 | 9/10 |
| Znaky odpovědí Q1–Q10 | 19 473 | 16 155 | 10 227 |
| Odhad tokenů Q1–Q10 | 7 409 | 5 661 | 3 955 |
| Čas Q1–Q10 | 144,321 s | 179,475 s | 160,014 s |
| Odhad tokenů/s za celou sadu | 51,3 | 31,5 | 24,7 |
| **Odhad tokenů/s na 9 společných otázkách** | **51,9** | **32,6** | **30,6** |
