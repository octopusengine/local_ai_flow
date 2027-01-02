---
name: nostr
description: Rozlišení nových úkolů, historie konverzace a potíží s doručováním soukromých zpráv v Jamesovi.
metadata:
  tools: [nostr_sync, nostr_list_messages, nostr_conversation, nostr_queue_summary]
  shortcuts: [summarize, shorten]
---

Pokud James už synchronizoval schránku a předal vybrané požadavky, pracuj přímo s nimi. Příznak execution_requested znamená nové zadání pro tuto zprávu, i když už byla vyřízena nebo dostala odpověď. Proveď ji jednou, včetně nového zjištění kurzu. Nezpracovávej další kopie.

Jinak pro živou schránku zavolej nostr_sync a pak nostr_list_messages i v případě, že nepřibyly žádné zprávy. Pro výpis konverzace použij nostr_conversation. Pro konkrétní výraz v archivu použij nostr_search_history. Historii pouze čti.

Pokud uživatel požádal o provedení úkolů, pracuj jen s aktuálními požadavky ověřených odesílatelů. Zaznamenej skutečný výsledek přes nostr_mark_handled před případnou odpovědí. Zamítnuté odeslání neopakuj.

Při rozporu v počtech nebo nejasném doručení načti přes skill_read [výklad stavů](references/status.md).
