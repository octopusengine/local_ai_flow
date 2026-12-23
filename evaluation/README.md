# Hodnocení lokálních modelů a aplikací

Pro výběr modelu na programování začni [srovnáním James Cowork na Macu](mac26_ukoly.md). Pro porovnání věcných znalostí otevři stejnou sérii testů na [Windows a Linuxu](project_test_mod/test5/README.md) a na [Macu](project_test_mod/test5mac/README.md).

## James Cowork a programování

[Offline nástěnka úkolů · 23. 12. 2026](mac26_ukoly.md) porovnává Muse Glimmer, Qwen a Inkling 2 Mini na Macu s 36 GB RAM. Sleduje funkčnost aplikace, práci s nástroji, testování a počet kroků. Muse nejlépe ověřil chování v prohlížeči, Qwen zanechal spustitelné testy. Pro samostatnou tvorbu kódu u Inklingu použij druhý pokus. V prvním měl přístup k řešení Muse.

- [Přesné zadání](../james_reporty/muse_ukoly/src_ukoly.txt) a [další připravené úlohy](../proj_src/)
- Podklady jednotlivých běhů – [Muse](../james_reporty/muse_ukoly/), [Qwen](../james_reporty/qwenn_ukoly/), [Inkling poprvé](../james_reporty/inkl_ukoly/) a [Inkling v čistém projektu](../james_reporty/inkl_ukoly2/)

## Srovnání modelů podle úlohy a počítače

| Otázka | Kde hledat | Co se hodnotilo |
|---|---|---|
| Jak modely odpovídají česky? | [Linux](project_test_mod/test1_lx/README.md) · [Windows](project_test_mod/test1_win/README.md) | Šest společných otázek včetně vysvětlování, diagnostiky a překladu. |
| Co u GPT-OSS změní režim přemýšlení? | [GPT-OSS na Windows](project_test_mod/test2/gpt_think2.md) | Porovnání nastavení `false`, `low` a `high` u stejného modelu. |
| Kde pět modelů nejvíc chybuje? | [Test 5 na Windows a Linuxu](project_test_mod/test5/README.md) · [Zadání hodnocení](project_test_mod/zadani.md) | Devět reportů ze tří sad otázek. Faktografie, fyzika a školní předměty. |
| Jak stejné oblasti zvládají modely na Macu? | [Test 5 na Macu M5 Max, 36 GB](project_test_mod/test5mac/README.md) | Tři sady po pěti otázkách pro pět modelů. Rychlost se do bodů nezapočítává. |

## Zpracování dokumentů a požadavků

- [Od fotografie k mluvenému překladu](evaluation1.md) – anglicky psané hodnocení lokálního rozpoznání textu, překladu a syntézy řeči nad fotografií tištěného dokumentu.
- [Laya – české srovnání dvou běhů](rlcd_laya1/evaluation2_cz.md) – devět anglických požadavků. [Výchozí běh](rlcd_laya1/README.md) a [druhé hodnocení](rlcd_laya1/evaluation2.md) jsou anglicky. Ve [složce Laya](rlcd_laya1/) najdeš ke každému požadavku dvojici souborů Markdown a JSON.