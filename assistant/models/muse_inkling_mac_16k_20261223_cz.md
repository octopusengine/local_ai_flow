# Muse a Inkling na Macu — 23. 12. 2026

Pro český text bych po tomto běhu zkusil jako první [Muse](muse-glimmer-1.5.md). Vrátil všech deset odpovědí a v překladu zvládl shodu lépe. [Inkling](inkling-2-mini.md) potřeboval na devět společně zodpovězených otázek o 10,9 % méně času. Pro výběr agenta na programování nebo práci s dlouhými dokumenty tato sada nestačí.

## Podmínky

[Český batch](../../flows/flow_batch_mac_muse_inkling_16k_cz.txt) spustil nejprve Muse a potom Inkling. Oba měly kontext 16 384, výstupní limit 2048, teplotu 0, seed 42, repeat_penalty 1,1 a think=false. Q0 slouží k zahřátí. Muse odpověděl za 0,857 s a Inkling za 18,307 s. Výchozí stav načtení modelů neznáme.

| Ukazatel bez Q0 | Muse | Inkling |
|---|---:|---:|
| Neprázdné odpovědi | 10/10 | 9/10 |
| Čas všech deseti pokusů | 167,764 s | 163,837 s |
| Čas devíti společných odpovědí | 147,822 s | 131,712 s |
| Medián společných odpovědí | 16,567 s | 14,226 s |

## Jednotlivé otázky

| Otázka | Muse (s) | Inkling (s) | Pozorování |
|---|---:|---:|---|
| Q1 | 6,722 | 9,055 | Inkling vysvětluje vliv vlnové délky. Muse zaměňuje rozptyl za odraz. |
| Q2 | 32,054 | 14,500 | Inkling podává stručnější srovnání TCP a UDP. |
| Q3 | 15,813 | 21,125 | Oba rozlišují dostupnost serveru, cestu API a název modelu. |
| Q4 | 5,749 | 24,077 | Muse používá správně „měření, která se … zdála“. Inkling píše „zdály“. |
| Q5 | 19,942 | 32,125 | Muse dodal tabulku českých králů. Inkling nevrátil finální text. Faktografii tabulky jsem samostatně neověřoval. |
| Q6 | 7,168 | 8,782 | Inkling uvádí i vzorec a výslovně odlišuje hypotézu od výsledku. |
| Q7 | 20,110 | 11,421 | Oba vysvětlují dýchání rostlin i za světla. |
| Q8 | 21,096 | 14,226 | Oba správně počítají proud a napětí. Muse přidal chybný výpočet výkonu. |
| Q9 | 22,543 | 14,194 | Oba vysvětlují sklon osy, zimu v Austrálii i lednové přísluní. |
| Q10 | 16,567 | 14,332 | Oba získali x = 2 a vyloučili −1. Inkling píše „Jediný řešení“. |

U Q8 vychází při proudu 0,04 A výkon na rezistorech 4 × 0,04 = 0,16 W a 8 × 0,04 = 0,32 W. Celkem tedy 0,48 W. Muse uvedl 1,6 W, 3,2 W a 4,8 W. Inkling výkony nepočítal. Zadání jejich číselné hodnoty nevyžadovalo.

U Q5 započítáváme do času všech pokusů i 32,125 s čekání na prázdnou odpověď. Log v kroku 23 potvrzuje vynechání zápisu do databáze. Celý běh skončil úspěšně za 353,6 s včetně zahřátí a režie. Příčinu prázdné odpovědi log neprokazuje.

## Opakování Muse

V anglické sadě byl text všech šesti odpovědí po odstranění časových značek a krajních mezer shodný při obou výstupních limitech. Součet časů byl 53,525 s při 2048 a 53,480 s při 8192. Pro tyto otázky stačil nižší limit. Také šest samostatných českých odpovědí odpovídalo textům Q1–Q6 v dávce.

Jde o dobu požadavků při různě dlouhých odpovědích. Z ní nelze odvodit tokeny za sekundu ani ověřit kapacitu kontextu 1M. Pro další běh doporučuji zopakovat Q5 s oběma limity, zaznamenat done_reason, eval_count a prompt_eval_count a obrátit pořadí modelů.

Podklady v adresáři `james_reporty` tvoří `flow_batch_mac_muse_inkling_16k_cz.md`, `flow_mod_muse.md`, `flow_mod_muse_8k.md`, `flow_mod_muse_cz.md`, `log.txt` a `log_a.txt`.
