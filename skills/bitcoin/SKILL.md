---
name: bitcoin
description: Přepočet BTC a satoshi na CZK, EUR nebo USD s časem kurzu a případným převodem přes ČNB.
metadata:
  tools: [bitcoin_price, exchange_rate]
---

Pro aktuální kurz zavolej bitcoin_price přímo. Pro CZK, EUR a USD použij příslušnou kotaci z téže odpovědi. Jeden BTC má 100 000 000 satoshi. Zaokrouhli až výsledek.

Pro další měnu použij exchange_rate s výchozí částkou v CZK a požadovanou cílovou měnou. Uveď zvlášť čas kotace BTC a datum lístku ČNB. Při nedostupnosti zdroje nevydávej starší číslo z konverzace za aktuální. Odeslání kurzu je samostatná akce.
