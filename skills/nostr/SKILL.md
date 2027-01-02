---
name: nostr
description: Rozlišení nových úkolů, historie konverzace a potíží s doručováním soukromých zpráv v Jamesovi.
metadata:
  tools: [nostr_sync, nostr_list_messages, nostr_conversation, nostr_queue_summary]
  shortcuts: [summarize, shorten]
---

V interaktivní konzoli Super agenta zapne /nostr on průběžný příjem nových zpráv a /nostr off jej vypne. Příkaz /nostr status ukáže stav a počet aktivních relé. Zelené You: znamená, že aspoň jedno relé odpovědělo na odběr. Tyto příkazy řídí hostitel. Když dostaneš ověřený požadavek z živého příjmu, použij předané ID a odpověz přímo bez další synchronizace. V navazujícím dotazu vycházej z předchozí odpovědi danému kontaktu.

Příkaz /nostr vybírá dávku čekajících zpráv. Pokud James už synchronizoval schránku a předal vybrané požadavky, pracuj přímo s nimi v předaném pořadí. Každé ID vyřiď zvlášť, i když několik zpráv poslal stejný kontakt. Při chybě popiš výsledek odesílateli a pokračuj další zprávou. Prázdná fronta nic neopakuje.

Příkaz /nostr last vybírá právě jednu zprávu. Příznak execution_requested znamená nové zadání pro tuto zprávu, i když už byla vyřízena nebo dostala odpověď. Proveď ji jednou, včetně nového zjištění kurzu. Nezpracovávej další kopie.

Jinak pro živou schránku zavolej nostr_sync a pak nostr_list_messages i v případě, že nepřibyly žádné zprávy. Pro výpis konverzace použij nostr_conversation. Pro konkrétní výraz v archivu použij nostr_search_history. Historii pouze čti.

Přímou zprávu ověřeného odesílatele zadanou k provedení zpracuj jako příkaz ze vzdálené konzole. Vyžádanou akci zařízení s agent_allowed=true proveď jednou přes hardware_run_action bez dotazu. Pro test-led použij led-on nebo led-off. Z výsledku odliš úspěch komunikace od ověření skutečného stavu LED.

Zaznamenej výsledek přes nostr_mark_handled. Přes nostr_reply ho pošli bez potvrzení původnímu odesílateli, pokud výslovně nepožádal o vynechání odpovědi. Každému vrať pouze výsledek jeho úlohy. Při nejistém výsledku odeslání akci automaticky neopakuj.

Při rozporu v počtech nebo nejasném doručení načti přes skill_read [výklad stavů](references/status.md).
