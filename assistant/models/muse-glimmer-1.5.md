# muse-glimmer-1.5:30b

## Muse Glimmer 1.5 na Macu

[Meta](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B) uvádí 30 miliard parametrů a zaměření na programování a práci agentů. [Ollama](https://ollama.com/library/muse-glimmer-1.5) pro tag `30b` nabízí textový i obrazový vstup, volání nástrojů a režimy uvažování. Výstupem je text. Model tak může například popsat snímek obrazovky nebo připravit zadání pro generátor obrázků.

| Vlastnost | Hodnota |
| --- | --- |
| [Balíček Ollama](https://ollama.com/library/muse-glimmer-1.5:30b) | přibližně 19 GB |
| Maximální kontext | 1M tokenů |
| Licence | Apache 2.0 |

## Použití v Jamesovi

- V Chatu začněte příkazem [`/task task_muse.json`](../tasks/task_muse.json). Kontext je 16K a limit odpovědi 2048 tokenů. [Varianta 8K](../tasks/task_muse_8k.json) zvyšuje limit odpovědi na 8192.
- Na Macu používají Muse [Super agent 27](../../doc_ollama_james/super_agent27_cz.md) (256K) a code_muse (128K). Pro 1M je k dispozici úloha Chatu a test ve Flow.

- Ve Flow → TEST začněte [krátkým testem](../../flows/flow_muse_16k_smoke.txt) a [celou sadou](../../flows/flow_muse_16k_full.txt). Pak zkuste vyhledat údaj v archivu při [64K](../../flows/flow_muse_64k_recall.txt), [256K](../../flows/flow_muse_256k_recall.txt) a [1M](../../flows/flow_muse_1m_recall.txt). Skutečnou délku vstupu najdete v `results[].raw.prompt_eval_count` v reportu `dest/model_tests/<čas>/report.json`.

Velikost okna v názvu testu je požadovaná hodnota. Praktický limit na Macu M5 Max zatím nemáme změřený.

## Srovnání na Macu

V [Jamesovi](../../james/README.md) vyberte Setup → hardware → MAC 36 GB (`mac36`). Přiřazení modelů je v [konfiguraci Jamese](../../james/james.json), parametry v [profilech agentů](../../agent/agents.json).

Ve Flow → BATCH spusťte [společný český test Muse a Inklingu](../../flows/flow_batch_mac_muse_inkling_16k_cz.txt). Oba modely dostanou po zahřátí stejných deset otázek s kontextem 16K, limitem 2048 tokenů, teplotou 0 a seedem 42. Při hodnocení času vynechte Q0.

Údaje výše vycházejí z dokumentace. Velikost balíčku nezahrnuje paměť pro kontext. Místní instalaci a běžící model ověříte příkazy

```sh
ollama show muse-glimmer-1.5:30b
ollama ps
```

[Přehled modelů](README.md) · [inkling-2-mini:26b-a5b-nvfp4](inkling-2-mini.md)
