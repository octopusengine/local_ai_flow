---
name: python
description: Reprodukce chyby Pythonu v aktivním projektu, výběr interpretu a ověření opravy cíleným testem.
metadata:
  tools: [python_runtime_info, find_text, read_file, run_python]
  shortcuts: [review, test]
---

Nejdřív zjisti interpret přes python_runtime_info. Při chybě importu porovnej verzi a cestu interpretu s prostředím, ve kterém uživatel chybu pozoroval. Instalaci balíčku nenavrhuj jako první krok, pokud existuje jiné projektové prostředí.

Podle posledního relevantního rámce tracebacku najdi místo chyby a nejbližší test. Pro opravu nejprve reprodukuj selhání, změň nejmenší potřebnou část a zopakuj stejný test ve stejném prostředí. Ve výsledku uveď příkaz, interpret a výsledek.
