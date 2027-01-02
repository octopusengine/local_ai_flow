Počty ve schránce

- nostr_status počítá archiv. nostr_queue_summary rozlišuje vyřízené zprávy, požadavky překonané pozdější odpovědí a viditelnou část fronty.
- outside_window je součást pending. Nezapočítej ji dvakrát. Jestli je visible menší než pending, uveď i počet mimo aktuální výpis.
- nostr_inbox_check srovnává obálky na jednotlivých relé. Stejná obálka se může objevit vícekrát.
- nostr_delivery_status potvrzuje přijetí relé. O přečtení adresátem údaj nemáme.
