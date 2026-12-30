# Runner Image · Jak psát flow

Příručka pro [runner_image.py](../runner_image.py) v0.93. Flow je textový soubor s příkazy, proměnnými a cykly. Runner sestaví argumenty a spouští příkazy postupně. Obrázky vytváří [cli_image.py](../cli_image.py). Jeho modely a přepínače popisuje [příručka CLI](cli_image_cz.md).

**Obsah** · [První obrázek](#start) · [Proměnné](#vars) · [Cykly](#loops) · [Skládání promptu](#join) · [Šablony](#render) · [Náhoda a barvy](#random) · [Prefixy](#prefix) · [Skupiny](#groups) · [Obrázkové vstupy](#files) · [Recepty](#recipes) · [Diagnostika](#debug)

<a id="start"></a>
## 1. První obrázek

V projektu vytvoř soubor `flow/prvni.txt` v UTF-8. Stačí jeden řádek.

```text
python cli_image.py -M turbo -p "A red paper boat on calm water." -s 42 -W 1024 -H 768 -n ./dest_base/prvni/boat
```

V PowerShellu přejdi do projektu. Nejprve si nech vypsat rozbalený příkaz. Teprve poslední řádek spustí generování.

```powershell
Set-Location D:\data_codex\cli_image
python runner_image.py --version
python runner_image.py prvni --dry-run
python runner_image.py flow/prvni.txt
```

| Argument runneru | Chování |
|---|---|
| `prvni` nebo `prvni.txt` | Doplní chybějící příponu a hledá nejdřív v kořeni, pak ve `flow/`. |
| `flow/prvni.txt` | Cesta vzhledem ke složce runneru. |
| `"D:/data_codex/moje flow/test.txt"` | Absolutní cesta. Pokud soubor nenajde, zkusí ještě stejné jméno ve `flow/`. |
| `--dry-run` bez názvu | Vybere první soubor ze seřazených `flow/*.txt` a vypíše průchod. |
| bez argumentů | První nalezené flow **rovnou spustí**. Pro konkrétní úlohu vždy uveď jméno. |

`--dry-run` čte soubory, vyhodnotí proměnné, losuje a projde cykly. Příkazy vypíše, ale nespustí je. Neověří dostupnost modelu, platnost voleb CLI ani výsledný vzhled. Další spuštění losuje znovu.

V ukázkách `-M` vybírá model, `-p` předává prompt, `-s` seed generátoru, `-W` a `-H` rozměry a `-n` výstupní jméno. Každý blok s flow je samostatný příklad. U obrázkových vstupů přizpůsob cesty svým souborům.

<a id="vars"></a>
## 2. Proměnné, řádky a komentáře

```text
# Barvu lze zapsat i bez uvozovek.
$color = "dark pink"
$seed = 42
$object = paper boat
$P = A ${color} ${object} on still water.
python cli_image.py -M turbo -p "$P" -s $seed -n ./dest_base/boat/boat_${seed}_pink
```

- Jméno začíná písmenem A–Z, a–z nebo podtržítkem. Dál smí obsahovat i číslice. `$C` a `$c` jsou různé proměnné. Hodnotu definuj před použitím.
- `$seed` a `${seed}` znamenají totéž. Ve jméně `${seed}_pink` závorky zabrání hledání proměnné `$seed_pink`.
- `$C = dark pink`, `$C = "dark pink"` a `$C = 'dark pink'` uloží stejný text. Odstraní se jeden pár vnějších uvozovek. Čísla se v běžném přiřazení předávají jako text. Runner nepočítá aritmetické výrazy.
- Jedna instrukce patří na jeden řádek. Výjimkou jsou [skupiny fragmentů](#groups). Odsazení pomáhá orientaci, blok uzavírá `@endfor`.
- Prázdné řádky a řádky začínající po odsazení znakem `#` se přeskočí. Komentář za příkazem přes `#` nepiš, stal by se součástí hodnoty nebo argumentů. `$C = #FF1493` funguje.
- Uzavřené `<!-- poznámky -->` lze vložit i doprostřed řádku nebo přes více řádků. Runner je odstraňuje ve flow i v načítaných promptech. V samotných promptech se řádky s `#` zachovají.
- Příkazy se rozdělí na argumenty před dosazením hodnot. I víceřádkový `"$P"` s uvozovkami uvnitř dorazí jako jediný argument. Na Windows používej v cestách dopředná lomítka a cesty s mezerami uzavírej do uvozovek.

**Spouštění příkazů.** Běžný řádek může spustit libovolný program. Používej důvěryhodná flow. Runner spouští příkazy přímo z adresáře projektu, bez shellu. Roury, přesměrování a `&&` nemají funkci jako v PowerShellu. Spouštěče `python`, `python3` a `py` runner nahradí vlastním interpretem. Při nenulovém návratovém kódu se dávka zastaví.

<a id="loops"></a>
## 3. Cykly od seznamu po matici parametrů

```text
$P = A porcelain cup on a wooden table.
@for seed in 11,22,33
    python cli_image.py -M turbo -p "$P" -s $seed -n ./dest_base/cups/cup_$seed
@endfor
```

V hlavičce píšeš jméno bez `$`. V těle čteš hodnotu přes `$seed`. Pořadí i opakované položky zůstávají zachované.

| Hlavička | Hodnoty |
|---|---|
| `@for N in 3` | Jedna iterace s hodnotou 3 |
| `@for N in 1..3` | 1, 2, 3 |
| `@for N in 3..1` | 3, 2, 1 |
| `@for N in -2..3 step 2` | −2, 0, 2 |
| `@for N in 10..0 step -5` | 10, 5, 0 |
| `@for N in (1,4,9)` | Obyčejný seznam 1, 4, 9 |
| `@for N in (1..3)` | Rozsah v závorkách |
| `@for C in dark pink,deep blue` | Dva víceslovné texty |

Rozsah pracuje s celými čísly. Koncová hodnota se použije, pokud na ni krok přesně vyjde. Krok musí být nenulový a vést k cíli. Rozsah napiš přímo do hlavičky. `1..$limit` se po dosazení znovu neparsuje.

### Vnoření a platnost hodnot

```text
$seed = 42
@for C in red,blue
    $P = @render(/bgrc, color=$C)
    @for W in 768,1024
        python cli_image.py -M turbo -p "$P" -s $seed -W $W -H 768 -n ./dest_base/grid/${C}_${W}
    @endfor
@endfor
```

Vzniknou čtyři kombinace. Každá iterace dostane kopii proměnných z vnější úrovně. Vnitřní cyklus vidí `$P`, změny uvnitř se po návratu ztratí. Hodnotu společnou pro celou sérii nastav před cyklem. Hodnotu pro každý obrázek nastav uvnitř.

### Texty s čárkami v obyčejném @for

Jednoduchý seznam `@for` dělí každá čárka, i uvnitř uvozovek. Ulož celé fráze předem. Proměnné se dosadí až po rozdělení seznamu.

```text
$a = "dark pink, glossy"
$b = "deep blue, metallic"
@for color in $a,$b
    $P = @render(/bgrc, color=$color)
    python cli_image.py -M turbo -p "$P" -s 42
@endfor
```

`@exit` na vlastním řádku ukončí celé flow včetně všech vnějších cyklů. Hodí se za první příkaz uvnitř smyčky při zkoušce jednoho obrázku. Celý soubor se syntakticky načte před spuštěním, takže i za `@exit` musí být cykly uzavřené.

<a id="join"></a>
## 4. Jak sestavit prompt pomocí @join

```text
$intro = A small ceramic fox.
$B = bgr_graygradient
$background = @join("/${B}")
$P = @join(/is_foto, $intro, $background, "Soft light, subtle shadows.")
python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/fox
```

`@join` ořízne okraje jednotlivých částí a spojí je v daném pořadí jedním novým řádkem. Částí může být libovolný kladný počet. Prázdné argumenty a prázdné soubory způsobí chybu.

| Argument v `@join(...)` | Význam |
|---|---|
| `/is_foto` | Načte první nalezený `is_foto.txt` z konfigurace. |
| `"/${B}"` | Sestaví krátký název z proměnné a načte soubor. |
| `./prom/is_foto.txt` | Čte konkrétní soubor přímo. |
| `"./prom/${B}.txt"` | Po dosazení načte existující soubor s příponou `.txt`. |
| `$background` | Vloží hodnotu proměnné přímo, i kdyby začínala lomítkem. |
| `"Soft light, subtle shadows."` | Vloží doslovný text včetně čárky. |

**Pozor na cesty v uvozovkách.** Krátký odkaz `"/nazev"` vyžaduje existující prompt. U běžné cesty v uvozovkách může překlep vést k vložení samotného názvu jako textu. Pokud má neexistující soubor vyvolat chybu, použij krátký odkaz nebo cestu bez uvozovek a bez mezer.

### Kde se hledají fragmenty

V [cli_image.json](../cli_image.json) určuje pořadí položka `prompt_file`. Výřez konfigurace projektu

```json
{
  "prompt_file": ["prompt_base", "prom", "prom_test"]
}
```

Při `/bgrc` se zkouší `prompt_base/bgrc.txt`, potom `prom/bgrc.txt` a nakonec `prom_test/bgrc.txt`. Vyhraje první shoda. Pokud konfigurace nebo klíč chybí, použije se `prom/`. Starší zápis s jediným řetězcem označuje cestu k souboru, pro krátké názvy se použije jeho nadřazený adresář. Pro seznam adresářů použij pole i v případě jednoho adresáře.

<a id="render"></a>
## 5. Parametrické šablony s @render

Soubor [prom/bgrc.txt](../prom/bgrc.txt) obsahuje značku `{{color}}`. Runner načte šablonu a nahradí všechny výskyty této značky. Totéž funguje s více pojmenovanými parametry.

```text
$C = dark pink
$solid = @render(/bgrc, color=$C)
$gradient = @render(/bgrgrc, col1="dark pink", col2="deep blue")
$splash = @render(/bgrsplc, col1="#FF1493", col2="#00008B")
$caption = @render(/tex_blocklogo, text="Hello, world!")
$P = @join($gradient, $caption)
python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/hello
```

Připraví se tři pozadí, ale použije se jen `$gradient`. Pro změnu stačí v `@join` zaměnit proměnnou.

| Šablona | Parametry | Význam |
|---|---|---|
| [bgrc](../prom/bgrc.txt) | `color` | Jednobarevné matné pozadí |
| [bgrgrc](../prom/bgrgrc.txt) | `col1`, `col2` | Plynulý přechod shora dolů od první barvy ke druhé |
| [bgrsplc](../prom/bgrsplc.txt) | `col1`, `col2` | Tři až pět velkých cákanců na bílém podkladu |
| [tex_blocklogo](../prom/tex_blocklogo.txt) | `text` | Nápis s konkrétním stylem písma |

### Vlastní šablona

Do `prom/card_demo.txt` ulož například následující jediný řádek.

```plain
A {{material}} vase on a {{color}} backdrop. A thin {{color}} stripe runs around the vase.
```

Pak ve flow použij `$P = @render(/card_demo, material="brushed steel", color="deep blue")`. Obě značky `{{color}}` dostanou stejnou hodnotu.

- Jména parametrů rozlišují velikost písmen. `{{ color }}` funguje stejně jako `{{color}}`. Každý požadovaný klíč předej právě jednou. Chybějící, nadbytečné, duplicitní a prázdné parametry vyvolají chybu.
- Víceslovnou hodnotu přímo v argumentu uzavři do uvozovek, například `color="dark pink"`. U proměnné stačí `color=$C`.
- První argument je krátký název `/fragment` nebo sestavený název `"/${T}"`. Samotné `@join` značky `{{...}}` nevyplní.
- Dosazení probíhá jednou. Potřebuješ-li výsledek jiné direktivy, připrav ho na samostatném řádku. Hotový text vkládej přes `@join($P, $caption)`.


<a id="random"></a>
## 6. Náhodný výběr a barvy

### Seznam, rozsah nebo hotové texty

```text
$C = @random in dark pink,deep blue,metallic silver
$finish = @random in "dark pink, glossy","deep blue, metallic",silver
$phrase = @random in I don't know,"Hello, world!",Try again
$seed = @random in 10..30 step 5
$A = @render(/bgrc, color=$C)
$B = @render(/bgrc, color=$finish)
$bg = @random in $A,$B
$tx = @render(/tex_blocklogo, text=$phrase)
$P = @join($bg, $tx)
python cli_image.py -M turbo -p "$P" -s $seed
```

`@random in` vybere jednu položku při každém vykonání přiřazení. Výběry se mohou opakovat. V předchozím příkladu má `$finish` tři možnosti a `$seed` pět možností (10, 15, 20, 25, 30).

- Jednoduché i dvojité uvozovky na začátku položky chrání vnitřní čárky. Vnější pár se odstraní. Apostrof v `don't` zůstane součástí slova.
- Seznam může kombinovat uvozené a neuzavřené položky. Mezi dvěma oddělovači nesmí chybět hodnota.
- `@random in $A,$B` zachová nové řádky i čárky uvnitř obou textů. Obě proměnné musí být definované. Jejich obsah se dál nedělí.
- Pro běžný náhodný seznam nepoužívej kulaté závorky. `@random in (a,b)` označuje skupinu dvou fragmentů.
- `-s 42` nastaví seed pro CLI. Losování v runneru probíhá samostatně. Pro přesné zopakování si ulož skutečně vypsaný příkaz, prompt, seed a zvolené vstupy.

### @random_color

```text
$C1 = @random_color
$C2 = @random_color
$bg = @render(/bgrgrc, col1=$C1, col2=$C2)
python cli_image.py -M turbo -p "$bg" -s 42 -n ./dest_base/colors/${C1}_${C2}
```

Každé volání bez závorek vylosuje jednu z 16 777 216 RGB hodnot. Výsledkem je `#RRGGBB` s velkými písmeny a úvodními nulami, například `#00ABCD`. Dvě volání nezaručují kontrast ani odlišnost. Runner předává modelu text, výsledný odstín obrázku se může lišit.

Pro předem vybranou paletu použij `$C = @random in "#FF1493","#191970","#00ABCD"`. Pro přesnější slovní zadání lze napsat `$C = "deep pink (#FF1493)"`. Má-li se stejná barva objevit ve více šablonách, vylosuj ji jednou a opakovaně předej `$C`.

<a id="prefix"></a>
## 7. Výběr ze souborů přes @prefix

### Jedna náhodná šablona a jeden náhodný obsah

```text
$C = @random in @prefix("col_")
$color = @join("/${C}")
$bg = @render(/bgrc, color=$color)
$T = @random in @prefix("tex_")
$tx = @render("/${T}", text="Color study")
$P = @join($bg, $tx)
python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/palette/${C}_${T}
```

**Klíčový rozdíl** je mezi názvem a obsahem. Když padne `col_blue`, v `$C` je řetězec `col_blue`. Až `@join("/${C}")` načte popis barvy. Do `color=` patří `$color`, do názvu výstupu se hodí `$C`. U `$T` načtení i vyplnění provede přímo `@render`.

### Všechny položky a více prefixů

```text
@for B in @prefix("bgr_gray","bgr_copper")
    $bg = @join("/${B}")
    $P = @join("A small white vase.", $bg)
    python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/backgrounds/${B}
@endfor
```

- `@for` projde všechny shody v seřazeném pořadí a hlásí průběh. `$B = @random in @prefix("bgr_gray","bgr_copper")` vybere jediný název ze sjednoceného seznamu.
- Prefix je doslovný začátek názvu. Pro soubory `tex_*` se píše `@prefix("tex_")` bez hvězdičky. Povolena jsou písmena A–Z, a–z, číslice, podtržítko a pomlčka. Prefixy musí být v uvozovkách.
- Prohledávají se přímo adresáře z `prompt_file`, bez podadresářů. Výsledek neobsahuje příponu `.txt`. Stejné jméno se objeví jednou i při překryvu prefixů. Při načtení platí pořadí adresářů.
- Prázdný výběr je chyba. `@for` si seznam připraví během načítání flow, `@random` při každém vykonání. Samostatné `$T = @prefix("tex_")` výběr neprovede.
- Seskupuj šablony se stejnými parametry. Prefix `bgr_` vybírá jiné názvy než `bgrc`, `bgrgrc` a `bgrsplc`. Příliš široký prefix může smíchat hotové fragmenty se šablonami.

<a id="groups"></a>
## 8. Skupiny fragmentů

Skupina spojuje související soubory. Čárka uvnitř závorek přidá další fragment ke stejnému promptu, čárka mezi skupinami oddělí varianty.

### Náhodná skupina na jednom řádku

```text
$style = @random in (/is_foto,/bgr_graygradient), (is_foto,bgr_copperfluid)
$P = @join("A polished stone sphere.", $style)
python cli_image.py -M turbo -p "$P" -s 42
```

Runner vybere jednu skupinu a načte její fragmenty v pořadí zápisu. Uvnitř skupiny je úvodní lomítko volitelné. `$style` je hotový text. Automatický `$style_name` je zde v obou případech `is_foto`, protože se bere název prvního fragmentu. Pro rozlišení variant přidej vlastní označení.

### Pojmenované skupiny a náhodný fragment uvnitř

```text
@for N in 1..3
    $style = @random in
        ("gray", /is_foto, /bgr_graygradient),
        ("mixed", /is_foto, @prefix("bgr_gray","bgr_copper"))
    $P = @join("A polished stone sphere.", $style)
    python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/styles/${N}_${style_name}
@endfor
```

První položka v uvozovkách pojmenuje skupinu. Do promptu se nepřidává. Použij písmena, číslice, podtržítka nebo pomlčky bez mezer. Každý `@prefix` vybere jeden soubor nezávisle, až když na danou skupinu přijde řada. Lze použít i více takových výběrů v jedné skupině.

### Všechny skupiny v pořadí

```text
$B = bgr_graygradient
@for style in
    ("gray", /is_foto, /${B}),
    ("copper", /is_foto, /bgr_copperfluid)
    $P = @join("A polished stone sphere.", $style)
    python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/styles/${style_index}_${style_name}
@endfor
```

| Druh výběru | `$style` | `$style_name` | `$style_index` |
|---|---|---|---|
| Obyčejný seznam nebo samostatný prefix | Hodnota nebo název | Nevytváří se | Nevytváří se |
| Náhodná skupina | Spojený obsah | Označení skupiny | Nevytváří se |
| Cyklus přes skupiny | Spojený obsah | Označení skupiny | Pořadí od 1 |

Odvozená jména vycházejí ze jména proměnné. Například `@for scene` vytvoří ve skupinovém režimu `$scene_name` a `$scene_index`.

**Pravidla zápisu** 

- U víceřádkového zápisu může hlavička končit slovem `in`. Každou skupinu napiš celou na jeden řádek, mezi skupinami ponech čárku. Za poslední skupinou čárka není.
- Jedinou skupinu v cyklu začni lomítkem nebo označením. `@for S in (/a,/b)` načte jednu kombinaci. `@for S in (a,b)` projde dvě běžné hodnoty.
- Ve skupině se očekávají názvy fragmentů, případně prefixy. Proměnná v názvu musí po dosazení vytvořit platné jméno. Skupina sama nevyplní `{{color}}`. Pro losování již vyplněných šablon použij `@random in $A,$B`.

<a id="files"></a>
## 9. Obrázkové vstupy, úpravy a slučování

Cesty v této kapitole jsou vzorové. Před spuštěním je nahraď cestami ke svým obrázkům. Rozlišuj jeden vstup pro `-e` a uspořádaný seznam pro `-m --files`.

### Jeden vstup, různý počet kroků

```text
$img = "./src/my photo.jpg"
$name = @file_name($img)
@for steps in 10..30 step 10
    python cli_image.py -e "$img" -p "Render in frosted glass." -s 42 -t $steps -n ./dest_base/edit/${name}_${steps}
@endfor
```

`@file_name($img)` očekává jednu proměnnou s cestou. Z `./src/my photo.jpg` vrátí `my photo`. Funguje i pro více teček, například `art.v2.png` dá `art.v2`. Funkce sama soubor neotvírá.

### Náhodný obrázek z adresáře

```text
$dir = ./src/artifacts
@for N in 1..5
    $img = @random in @files_in_dir("$dir")
    $name = @file_name($img)
    python cli_image.py -e "$img" -p "Turn the object into ceramic." -s 42 -n ./dest_base/edit/${N}_${name}
@endfor
```

Výběr se může opakovat. Pořadí `$N` proto patří do názvu výstupu. Chceš-li postupně upravit konkrétní soubory, použij `@for img in ./src/a.png,./src/b.jpg`. Přímý průchod `@for img in @files_in_dir(...)` runner nepodporuje.

### Ručně dané pořadí referencí

```text
$subject = "./src/subject 1.png"
$refs = @files("./src/room.jpg", $subject)
python cli_image.py -m --files $refs -p "Place the object from image two in the room from image one." -n ./dest_base/merge/room
```

`@files` sestaví seznam cest v daném pořadí bez čtení obsahu. Každá položka se předá CLI jako samostatný argument. Používej `$refs` samostatně, případně `"$refs"`. Nelze ji vložit do textu, do `@join` ani za `--files=`. U cest bez přípony se při zpracování merge v CLI používá `output.format` z konfigurace.

### Všechny reference z adresáře

```text
$refs = @files_in_dir("./src/m1")
python cli_image.py -m --files $refs -p "Arrange the reference objects on one table." -n ./dest_base/merge/table
```

`@files_in_dir` načte cesty k PNG, JPG a JPEG přímo v adresáři, bez rekurze. Seřadí je podle jména bez ohledu na velikost písmen. Pořadí lze řídit jmény `01_room.jpg`, `02_object.png`. Chybějící adresář nebo žádná podporovaná fotografie vyvolá chybu už při `--dry-run`.

### Přenesení efektu na architekturu

```text
$raw = @join(/eff_alien)
$env = @env_effect($raw)
$refs = @files("./src/room.jpg", "./src/object.png")
$P = @join("Apply the effect to the architecture in the first image.", $env)
python cli_image.py -m --files $refs -p "$P" -n ./dest_base/merge/effect
```

`@env_effect` pracuje s textem jedné proměnné. Ořízne počáteční označení `EFFECT:` včetně případných hvězdiček a nahradí celé anglické slovo `subject` výrazem `architecture` bez ohledu na velikost písmen. `$raw` zůstane původní. Jde o jednoduchou textovou úpravu, takže si výsledek přečti v náhledu.


<a id="recipes"></a>
## 10. Hotové recepty

### Porovnání dvou pozadí za stejných podmínek

Pro každou dvojici barev vytvoř dva obrázky se stejným nápisem, písmem a seedem. Barvy vylosuj ve vnějším cyklu. Dva příkazy uvnitř zajistí, že se vždy použijí obě pozadí.

```text
$seed = 42
$tx = @render(/tex_blocklogo, text="COLOR")
@for N in 1..3
    $C1 = @random_color
    $C2 = @random_color
    $A = @render(/bgrgrc, col1=$C1, col2=$C2)
    $B = @render(/bgrsplc, col1=$C1, col2=$C2)
    $grad = @join($A, $tx)
    $spl = @join($B, $tx)
    python cli_image.py -M turbo -p "$grad" -s $seed -n ./dest_base/pairs/${N}_gradient
    python cli_image.py -M turbo -p "$spl" -s $seed -n ./dest_base/pairs/${N}_splash
@endfor
```

### Gradient nebo splash se správným nápisem

Zkrácená varianta [flow_gradient_splash.txt](../flow/flow_gradient_splash.txt). Původní flow má 99 iterací. Zde se provedou tři.

```text
@for N in 1..3
    $C1 = @random_color
    $C2 = @random_color
    $T = @random in @prefix("tex_")
    $seed = @random in 1..999

    $grad_bg = @render(/bgrgrc, col1=$C1, col2=$C2)
    $grad_text = @render("/${T}", text="gradient")
    $gradient = @join($grad_bg, $grad_text)

    $spl_bg = @render(/bgrsplc, col1=$C1, col2=$C2)
    $spl_text = @render("/${T}", text="splash")
    $splash = @join($spl_bg, $spl_text)

    $P = @random in $gradient,$splash
    python cli_image.py -M turbo -p "$P" -s $seed -W 1024 -H 768 -n ./dest_base/gradient_splash/${N}_${T}_${seed}
@endfor
```

**Proč losovat až na konci?** Při dvou samostatných výběrech by se mohl objevit nápis „splash“ na gradientu. Tady se nejdřív sestaví obě správné dvojice a losuje se celý prompt. Jeden průchod tak vyvolá jediné generování. Obě šablony se přesto načítají, takže obě musí existovat. Náhodný výběr nezaručí přesně polovinu od každého typu.

### Další flow v projektu

| Soubor | Co si z něj vzít |
|---|---|
| [flow_bgrc.txt](../flow/flow_bgrc.txt) | Projít celou paletu `col_` se stejným předmětem a seedem. |
| [flow_is_tex_bgr.txt](../flow/flow_is_tex_bgr.txt) | Zkombinovat styl, písmo, pozadí a spojovací instrukci. |
| [flowx_android_col.txt](../flow/flowx_android_col.txt) | Oddělit jméno vybrané barvy od jejího obsahu a skládat více částí scény. Vyžaduje i vlastní sady fragmentů. |

<a id="debug"></a>
## 11. Kontrola a řešení chyb

```powershell
python runner_image.py flow/flow_gradient_splash.txt --dry-run
python -m unittest test_runner_image
```

V náhledu najdi první problematické přiřazení a pak výsledný příkaz. U delšího flow dočasně sniž rozsah na `1..2`. Chceš-li ověřit jen přípravu proměnných, vlož `@exit` před generování.

```text
$C = @random_color
$bg = @render(/bgrc, color=$C)
@exit
python cli_image.py -M turbo -p "$bg"
```

Při `--dry-run` uvidíš hodnoty `$C` a `$bg`. Poslední příkaz se kvůli `@exit` ani nevypíše. Před ostrým spuštěním zastavení odstraň.

| Příznak | Kontrola nebo oprava |
|---|---|
| `flow file not found` | Zkontroluj cestu vzhledem ke složce runneru a příponu souboru. |
| `undefined variable` | Prověř velikost písmen, pořadí přiřazení, platnost uvnitř smyčky a zápis `${N}_text`. |
| `missing '@endfor'` nebo `unexpected '@endfor'` | Každá hlavička potřebuje právě jedno ukončení. |
| `expected another fragment group` | Po `in` na samostatném řádku musí přijít skupina. Za poslední skupinou nesmí zůstat čárka. |
| `invalid value list` | Hledej dvě čárky za sebou nebo čárku na konci seznamu. |
| Prefix nic nenajde | Zkontroluj `prompt_file`, prefix bez hvězdičky a názvy souborů přímo v adresáři. |
| Ve výsledku je `col_blue` místo popisu barvy | Po výběru názvu použij `$color = @join("/${C}")`. |
| V promptu zůstalo `{{text}}` | Šablona byla pouze načtena. Použij `@render` s parametrem `text`. |
| `missing` nebo `unknown` u šablony | Porovnej klíče s obsahem skutečně nalezeného souboru. Zkontroluj také pořadí adresářů. |
| `expected one value` | Víceslovný literál v `@render` uzavři do uvozovek nebo předej proměnnou. |
| Text se rozpadl na více položek | V `@random` uzavři celou položku do uvozovek, v `@for` použij předem připravenou proměnnou. |
| `is a file list` | Použij samostatný argument `--files $refs`. Pro jedinou náhodnou cestu použij `@random in @files_in_dir(...)`. |
| `command failed with exit code` | Runner příkaz spustil. Přečti předcházející výpis CLI a ověř vstupní soubory, parametry a model. |
| Opakuje se výstupní jméno | Přidej `${N}`, u skupin `${style_index}` nebo samostatný adresář pro novou dávku. Seed se může opakovat. |

### Rychlý přehled návratových hodnot

| Potřebuji | Zápis | Výsledek |
|---|---|---|
| Jednu hodnotu | `$x = @random in a,b,c` | Text jedné položky |
| HEX barvu | `$x = @random_color` | Text `#RRGGBB` |
| Jméno šablony | `$x = @random in @prefix("tex_")` | Název bez přípony |
| Obsah souboru | `$x = @join(/col_blue)` | Text fragmentu |
| Složený prompt | `$x = @join($A, $B)` | Text s novým řádkem mezi částmi |
| Vyplněnou šablonu | `$x = @render(/bgrc, color=$C)` | Text po dosazení |
| Náhodnou sadu | `$x = @random in ("a", /is_foto), ("b", /bgr_graygradient)` | Text a doprovodné `$x_name` |
| Efekt pro prostředí | `$x = @env_effect($raw)` | Upravený text |
| Jednu cestu | `$x = @random in @files_in_dir("./src")` | Cesta k obrázku |
| Základ názvu | `$x = @file_name($img)` | Jméno bez adresáře a poslední přípony |
| Více cest | `$x = @files("a.png","b.jpg")` | Seznam v zadaném pořadí |
| Celý adresář | `$x = @files_in_dir("./src")` | Seřazený seznam cest |

Podrobné chování ověřují [testy runneru](../test_runner_image.py). Vyhledávání fragmentů sdílí runner s CLI přes [prompt_paths.py](../prompt_paths.py).
