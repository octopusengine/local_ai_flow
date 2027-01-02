# Jam3$ a Nostr – příjem zpráv za běhu agenta

Návrh k rozhodnutí, 2. ledna 2027. Popisuje budoucí rozšíření Super agenta 27. Automatický příjem na pozadí zatím není implementovaný.

## Doporučení

Začal bych jedním procesem se dvěma vlákny. Přijímací vlákno udržuje spojení s relé a ukládá zprávy do SQLite. Hlavní vlákno obsluhuje konzoli, Ollamu a nástroje. V jednu chvíli provádí právě jeden úkol. O tom, co čeká, rozhoduje databáze. Signál jen zkrátí čekání na další kontrolu.

Samostatnou službu má smysl přidat, až bude potřeba přijímat zprávy i při vypnutém Jamesovi nebo obsluhovat více jeho instancí. Pokud stačí dočíst zprávy při spuštění, vyplatí se zůstat u vlákna.

## Co už projekt umí

| Místo | Současné chování | Dopad na návrh |
|---|---|---|
| [cli_nostr.py](cli_nostr.py) – `receive_friend_messages` | Připojuje se přes WebSocket, zpracovává události a umí ukončit synchronizaci po dokončení historie. Používá Tornado. | Oddělit obsluhu příchozí zprávy od podmínek ukončení. Zachovat jednorázový režim CLI. |
| [lib/nostr_mcp.py](lib/nostr_mcp.py) | `nostr_receive` čeká omezenou dobu. `nostr_sync` načte historii. Seznam i detail kontrolují klíč kontaktu a stáří vůči poslední odchozí zprávě. | Využít současnou autorizaci. Pro automatickou frontu vyřešit souběh více požadavků téhož kontaktu. |
| [lib/wrapp_nostr_db.py](lib/wrapp_nostr_db.py) | `record_message` řeší konflikt podle `event_id`. Archiv obsahuje i `rumor_id` a údaje o vyřízení a odpovědi. | Přidat evidenci práce odděleně od archivu. |
| [james.py](james.py) – `_run_cowork_coding_session` | Čeká v blokujícím `input()`. | Pro okamžité probuzení změnit obsluhu terminálu. |
| [lib/super_tools.py](lib/super_tools.py) | Odeslání zprávy a hardwarové akce žádají o souhlas přes `input()`. | Konzole musí mít jediného vlastníka i během schvalování. |

## Polling, timeout a publish/subscribe

| Varianta | Kdy se zpráva projeví | Nevýhoda |
|---|---|---|
| Synchronizace relé každých 30 s | Za běžného provozu průměrně za 15 s plus připojení a synchronizace | Opakovaně se stahuje překrývající se historie. |
| Kontrola po timeoutu ve smyčce agenta | Až se řízení vrátí do smyčky | Blokující vstup nebo dlouhé generování může kontrolu odložit na neurčito. |
| Trvalý odběr a pravidelné čtení lokální SQLite | Podle intervalu lokální kontroly | Jednoduchá první verze, ale opakovaně budí hlavní smyčku. |
| Trvalý odběr, SQLite a signál | Po uložení zprávy, jakmile je agent volný | Vyžaduje koordinaci s terminálem a obnovu spojení. |
| Samostatná služba a lokální IPC | I při zavřené konzoli se zprávy ukládají | Správa služby, přístup ke klíčům a koordinace více spotřebitelů. |

Na straně relé už princip publish/subscribe poskytuje Nostr. Lokálně pro jediného spotřebitele stačí `threading.Event`. Deset zpráv může vyvolat jediné probuzení, protože agent při kontrole načte frontu. Semafor počítá uvolnění, ale po restartu počet ztratí a při duplicitách se může rozcházet s databází. Broker typu MQTT bych zatím nezaváděl.

## Tok jedné zprávy

~~~text
Nostr relé → odběr NIP-17 → ověření a dešifrování → kontrola friends.json
                                                         ↓
                                                SQLite archiv + úkol
                                                         ↓ po COMMIT
konzole → plánovač úkolů ← probuzení nebo kontrolní timeout
                ↓
         Ollama + nástroje → případné schválení → výsledek a stav odpovědi
~~~

1. Přijímač ověří zprávu a skutečného autora podle klíče. Přezdívka slouží jen pro zobrazení. Veřejný stream je oddělený od soukromých příkazů.
2. V jedné transakci uloží zprávu a založí úkol, pokud ještě neexistuje. Když bude archiv a fronta zapisována zvlášť, musí startovací kontrola doplnit chybějící úkoly.
3. Po potvrzení transakce nastaví signál. Příjem nikdy nevolá Ollamu, neposílá odpovědi ani nečte klávesnici.
4. Plánovač při probuzení nejprve zruší signál a potom prohlédne databázi. Zpráva doručená během kontroly tak znovu nastaví signál. Při startu a každých 60 s provede kontrolu i bez signálu.
5. Volný agent převezme jeden úkol, znovu ověří oprávnění a spustí jej v určeném projektu. Po dokončení zkontroluje další čekající práci ještě před uspáním.

## Konzole a souběh

Samotné `Event.set()` nepřeruší běžící `input()`. Dvě souběžná čtení klávesnice by navíc mohla zaměnit text příkazu za souhlas s odesláním. Navrhuji jeden terminálový editor s asynchronním vstupem, například `prompt_toolkit` s `prompt_async()`. Přijímač může hlavní smyčku upozornit přes `loop.call_soon_threadsafe`. Když se použije tento mechanismus, není třeba přidávat druhý signál pro stejnou událost.

| Stav | Chování při příchodu zprávy |
|---|---|
| Prázdný řádek konzole | Spustit úkol, pokud je automatické zpracování zapnuté. |
| Uživatel píše | Zachovat rozepsaný řádek a zobrazit počet čekajících zpráv. Přednost má rozepsaný příkaz. |
| Ollama generuje nebo běží nástroj | Uložit zprávu. Mezi kroky lze zobrazit počet čekajících. Nový úkol začít až po dokončení současného. |
| Čeká se na souhlas | Zobrazit odesílatele, příjemce a přesný obsah či akci. Přijmout pouze místní rozhodnutí pro tuto konkrétní operaci. |
| Konzole není dostupná | Ponechat akci ve stavu čekání na souhlas. Nevysílat automaticky. |
| Ukončení relace | Zastavit odběr, uzavřít spojení, počkat na dokončení zápisu a ukončit vlákno. |

Pro první prototyp lze zachovat `input()` a frontu kontrolovat po Enteru a po skončení úkolu. To ověří příjem a ukládání, ale agent se při nečinnosti sám nerozběhne.

## Fronta, duplicity a restart

Navrhuji přidat tabulku `nostr_jobs` do stejné SQLite databáze. Minimální pole jsou odkaz na zprávu, profil, projekt, stav, čas převzetí, počet pokusů, výsledek a poslední chyba. Každé vlákno používá vlastní spojení. Transakce musí být krátké, bez čekání na síť, model nebo člověka.

- **Duplicity.** Stejnou událost z více relé zachytí stávající `event_id`. Pro různé obálky téhož obsahu použít jedinečný klíč z profilu příjemce, ověřeného autora a ověřeného `rumor_id`. Neshodovat zprávy jen podle textu, protože dva stejné dotazy na kurz mohou být záměrné.
- **Převzetí.** Změnit `pending` na `processing` podmíněným zápisem. Pokračovat pouze tehdy, když zápis změnil jeden řádek. Uvnitř jednoho kontaktu zachovat pořadí přijetí.
- **Dvě zprávy od stejného člověka.** Dnešní filtr podle poslední odchozí zprávy může po odpovědi na první dotaz skrýt druhý. Pro již přijaté úkoly evidovat vyřízení podle ID a upravit také kontrolu v detailu, označení a odpovědi. Starý archiv při migraci automaticky nespouštět.
- **Restart.** Čisté čtení lze po přerušení zopakovat. U zápisu, odeslání nebo ovládání zařízení s nejasným výsledkem přejít do `needs_review`. Automatické opakování by mohlo provést akci dvakrát.
- **Odpověď.** Oddělit stav práce od doručení. Po `nostr_mark_handled` může být úkol hotový a odpověď stále čekat na schválení. Zamítnutí zaznamenat a odeslání znovu nenabízet bez nového pokynu.

## Oprávnění a kontext

Přímý požadavek ověřeného kontaktu má stejné nástroje a omezení jako konzole ve zvoleném profilu. Automatické provádění by mělo být samostatně zapínatelné pro konkrétní projekt. Přepnutí projektu v konzoli nesmí přesunout čekající úkol do jiného adresáře.

Každý kontakt má vlastní historii oddělenou podle profilu a projektu. Do modelu předávat obsah konkrétního úkolu jako uživatelský vstup. Identitu, ID zprávy a adresáta drží hostitel mimo text příkazu. Při odebrání kontaktu z whitelistu zastavit jeho čekající práci. Obsah webu, přílohy a citace nepřebírají oprávnění autora.

### Příklad z reportu

Kontakt `holinky` napíše „Pošli mi kurs bitcoinu“. Agent načte kurz přes `bitcoin_price` bez dotazu na konzoli, připraví odpověď se zdrojem a časem kurzu a zaznamená výsledek. Teprve před odesláním ukáže přesný návrh místnímu uživateli. Pokud souhlas přijde výrazně později, zobrazí stáří kurzu. Změněný text vyžaduje nové schválení.

## Výpadky a provoz

Po dokončení historie ponechat živý odběr otevřený. Po výpadku obnovovat každé relé samostatně s rostoucí prodlevou, například 1, 2, 4 až 60 sekund s náhodným rozptylem. Při obnovení načíst překrývající se historii a odstranit duplicity. U NIP-17 se nespoléhat na přesný čas poslední obálky. Délku okna sladit s konfigurací synchronizace a očekávanou dobou výpadku.

Při aktivním odběru by běžná kontrola schránky měla číst lokální frontu. Ruční synchronizaci směrovat přes přijímač, aby se zbytečně nezakládala další spojení. Do stavu zobrazit počet připojených relé, čas poslední úspěšné synchronizace, délku fronty a počet akcí čekajících na souhlas. Nezapisovat obsah soukromých zpráv ani klíče do provozních logů.

## Etapy a ověření

1. **Příjem bez provádění.** Spustit odběr ve vlákně, ukládat úkoly a zobrazit frontu. Ověřit více relé, duplicitní obálky, neznámého autora, výpadek a restart.
2. **Probuzení konzole.** Zavést jedinou obsluhu vstupu. Ověřit probuzení bez Enteru, zachování rozepsaného řádku, příchod během generování a ztracený signál.
3. **Automatické zpracování.** Zapnout po projektech. Ověřit dvě zprávy od stejného kontaktu, odebrání z whitelistu, oddělení historie a zamítnutí odeslání. Simulovat pád těsně po odeslání před zápisem výsledku.
4. **Volitelná služba.** Pokud je nutný nepřetržitý příjem, přesunout odběr do procesu s vlastním životním cyklem. Začít kontrolou lokální SQLite, později přidat lokální IPC pro rychlé probuzení. Signál přenáší jen informaci o změně.

První praktický milník je jednoduchý. James čeká na prázdném řádku, přijde dotaz na kurz a bez stisku Enteru se objeví jediná žádost o schválení připravené odpovědi. Při odmítnutí se nic neodešle a po restartu se požadavek sám nezopakuje.
