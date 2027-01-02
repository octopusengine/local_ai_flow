---
name: diagnostics
description: Diagnostika pomalého nebo nedostupného lokálního modelu Ollama a jeho relace v Jamesovi.
metadata:
  tools: [session_info, ollama_status, system_info]
---

Porovnej model vybraný v session_info s načtenými modely v ollama_status. Prázdný seznam při úspěšném dotazu znamená, že právě není načten model. Při chybě spojení uveď přesný stav a neodvozuj z něj velikost dostupné paměti.

Při potížích s výkonem přepočítej size_bytes a vram_bytes na GiB dělením 2^30. Odděl celkovou RAM ze system_info od využití VRAM. Vyber jeden další test podle skutečně zjištěného problému. Bez zadání neměň konfiguraci ani nerestartuj server.
