# inkling-2-mini:26b-a5b-nvfp4

## Inkling 2 Mini na Macu

Podle [Thinking Machines Lab](https://thinkingmachines.ai/model-card/inkling-2-mini/) má model 26,4 miliardy parametrů a na jeden token aktivuje 5,4 miliardy. Prostřední vrstvy prochází opakovaně. [Ollama](https://ollama.com/library/inkling-2-mini) podporuje textový i obrazový vstup, volání nástrojů a uvažování. Model odpovídá textem.

| Vlastnost | Hodnota |
| --- | --- |
| [Balíček Ollama](https://ollama.com/library/inkling-2-mini:26b-a5b-nvfp4) | přibližně 20 GB, MLX pro Apple silicon, NVFP4 |
| Maximální kontext | 1M tokenů |
| Licence | Apache 2.0 |

## Použití v Jamesovi

- V Chatu vyberte [`/task task_inkling.json`](../tasks/task_inkling.json) pro kontext 4096 a limit odpovědi 2048 tokenů. [Varianta 8K](../tasks/task_inkling_8k.json) nastaví výstupní limit 8192 při stejném okně 4096. Skutečnou délku odpovědi omezuje i prostor zbývající po vstupu.
- Na Macu používají Inkling agenti `code64` (256K) a `image_prompter` (64K).
- Vyzkoušejte [cílený test](../../flows/flow_test_inkling.txt), [české otázky](../../flows/flow_mod_inkling_cz.txt) nebo [anglické otázky](../../flows/flow_mod_inkling.txt).

V [listopadovém měření na 36GB Macu](models_36g_ram2611_cz.md) se Inkling osvědčil při extrakci údajů a přesném formátování. U historických odpovědí se objevily věcné chyby. Tehdejším soupeřem byl Qwen, srovnání s Muse má vlastní test.

## Srovnání na Macu

V [Jamesovi](../../james/README.md) vyberte Setup → hardware → MAC 36 GB (`mac36`). Přiřazení modelů je v [konfiguraci Jamese](../../james/james.json), parametry v [profilech agentů](../../agent/agents.json).

Ve Flow → BATCH spusťte [společný český test Muse a Inklingu](../../flows/flow_batch_mac_muse_inkling_16k_cz.txt). Oba modely dostanou po zahřátí stejných deset otázek s kontextem 16K, limitem 2048 tokenů, teplotou 0 a seedem 42. Při hodnocení času vynechte Q0.

Údaje výše vycházejí z dokumentace. Velikost balíčku nezahrnuje paměť pro kontext. Místní instalaci a běžící model ověříte příkazy

```sh
ollama show inkling-2-mini:26b-a5b-nvfp4
ollama ps
```

[Přehled modelů](README.md) · [muse-glimmer-1.5:30b](muse-glimmer-1.5.md)
