# Runner Image · Writing flows

[Česká verze](runner_image_cz.md) · [runner_image.py](../runner_image.py) v0.93

A flow is a text file containing commands, variables and loops. The runner builds the arguments and runs each command in sequence. [cli_image.py](../cli_image.py) generates the images. See the [CLI guide in Czech](cli_image_cz.md) for models and command-line options.

**Contents** · [First image](#start) · [Variables](#vars) · [Loops](#loops) · [Building prompts](#join) · [Templates](#render) · [Random choices and colors](#random) · [Prefixes](#prefix) · [Groups](#groups) · [Image inputs](#files) · [Recipes](#recipes) · [Troubleshooting](#debug)

<a id="start"></a>
## 1. Your first image

Create `flow/prvni.txt` in the project and save it as UTF-8. Start with one line.

```text
python cli_image.py -M turbo -p "A red paper boat on calm water." -s 42 -W 1024 -H 768 -n ./dest_base/prvni/boat
```

Open PowerShell in the project directory. Check the version and preview the expanded command first. Only the last line starts image generation.

```powershell
Set-Location D:\data_codex\cli_image
python runner_image.py --version
python runner_image.py prvni --dry-run
python runner_image.py flow/prvni.txt
```

| Runner argument | Behavior |
|---|---|
| `prvni` or `prvni.txt` | Adds the extension if missing, then searches the project root followed by `flow/`. |
| `flow/prvni.txt` | Resolves the path relative to the runner directory. |
| `"D:/data_codex/moje flow/test.txt"` | Uses the absolute path. If the file is missing, the runner also checks `flow/` for the same filename. |
| `--dry-run` without a filename | Previews the first file in the sorted list of `flow/*.txt` files. |
| No arguments | **Immediately runs** the first file in that list. Specify a filename to select a particular flow. |

`--dry-run` reads files, evaluates variables, makes random selections and walks through loops. It prints commands without launching them. It cannot verify model availability, CLI options or the appearance of the final image. A later run makes fresh random selections.

In these examples, `-M` selects a model, `-p` supplies the prompt, `-s` sets the image seed, `-W` and `-H` set the dimensions and `-n` specifies the output name. Each flow block stands on its own. Adjust input paths to match your files.

<a id="vars"></a>
## 2. Variables, lines and comments

```text
# You can also write the color without quotes.
$color = "dark pink"
$seed = 42
$object = paper boat
$P = A ${color} ${object} on still water.
python cli_image.py -M turbo -p "$P" -s $seed -n ./dest_base/boat/boat_${seed}_pink
```

- Start names with an ASCII letter or underscore. Subsequent characters may also include digits. `$C` and `$c` are distinct. Define each variable before use.
- `$seed` and `${seed}` refer to the same value. In `${seed}_pink`, braces prevent the runner from looking for a variable named `$seed_pink`.
- `$C = dark pink`, `$C = "dark pink"` and `$C = 'dark pink'` store the same text. The runner removes one pair of outer quotes. Ordinary assignments treat numbers as text and do not evaluate arithmetic.
- Write one instruction per line, except for [fragment groups](#groups). Indent for readability and use `@endfor` to close each loop.
- The runner skips blank lines and lines whose first non-whitespace character is `#`. A trailing `#` comment becomes part of the value or command arguments. `$C = #FF1493` works.
- Closed `<!-- comments -->` can appear within a line or span several lines. The runner removes them from flows and prompt files. Lines starting with `#` in prompt files remain intact.
- The runner splits commands into arguments before substituting variables. Even a multiline `"$P"` containing quotes arrives as one argument. Use forward slashes in Windows paths and quote paths containing spaces.

**Running commands.** A command line can launch any program, so run only trusted flows. The runner starts programs directly in the project directory without a shell. PowerShell pipes, redirection and `&&` do not work here. The runner replaces `python`, `python3` and `py` with its own Python interpreter. A nonzero exit code stops the batch.

<a id="loops"></a>
## 3. Loops, lists and parameter combinations

```text
$P = A porcelain cup on a wooden table.
@for seed in 11,22,33
    python cli_image.py -M turbo -p "$P" -s $seed -n ./dest_base/cups/cup_$seed
@endfor
```

Write the loop variable without `$` in the header and read it as `$seed` inside the loop. Lists preserve order and duplicates.

| Header | Values |
|---|---|
| `@for N in 3` | One iteration with the value 3 |
| `@for N in 1..3` | 1, 2, 3 |
| `@for N in 3..1` | 3, 2, 1 |
| `@for N in -2..3 step 2` | −2, 0, 2 |
| `@for N in 10..0 step -5` | 10, 5, 0 |
| `@for N in (1,4,9)` | A plain list of 1, 4, 9 |
| `@for N in (1..3)` | A parenthesized range |
| `@for C in dark pink,deep blue` | Two multiword values |

Ranges use integers. The endpoint is included when the step lands on it. The step must be nonzero and point toward the endpoint. Write the range directly in the header. The runner does not parse `1..$limit` again after substitution.

### Nested loops and variable scope

```text
$seed = 42
@for C in red,blue
    $P = @render(/bgrc, color=$C)
    @for W in 768,1024
        python cli_image.py -M turbo -p "$P" -s $seed -W $W -H 768 -n ./dest_base/grid/${C}_${W}
    @endfor
@endfor
```

This produces four combinations. Each iteration gets a copy of the outer variables. The inner loop can read `$P`, but changes inside the loop disappear when the iteration ends. Assign shared values before the loop and per-image values inside it.

### Commas in a plain @for list

A plain `@for` list splits at every comma, including commas inside quotes. Store complete phrases in variables first. The runner substitutes their values after splitting the list.

```text
$a = "dark pink, glossy"
$b = "deep blue, metallic"
@for color in $a,$b
    $P = @render(/bgrc, color=$color)
    python cli_image.py -M turbo -p "$P" -s 42
@endfor
```

Use `@exit` on its own line to stop the entire flow, including outer loops. Place it after the first command inside a loop to try just one image. The runner parses the entire file before execution, so loops still need closing statements after `@exit`.

<a id="join"></a>
## 4. Building a prompt with @join

```text
$intro = A small ceramic fox.
$B = bgr_graygradient
$background = @join("/${B}")
$P = @join(/is_foto, $intro, $background, "Soft light, subtle shadows.")
python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/fox
```

`@join` trims each part and combines the parts in order with one newline between them. Supply one or more arguments. Empty arguments and empty files cause errors.

| Argument in `@join(...)` | Meaning |
|---|---|
| `/is_foto` | Reads the first matching `is_foto.txt` in the configured search order. |
| `"/${B}"` | Builds a short name from a variable and reads the file. |
| `./prom/is_foto.txt` | Reads a specific file directly. |
| `"./prom/${B}.txt"` | Reads an existing `.txt` file after substitution. |
| `$background` | Inserts the value directly, even if it starts with a slash. |
| `"Soft light, subtle shadows."` | Inserts literal text, including the comma. |

**Quoted paths.** A short reference like `"/name"` requires an existing prompt. A typo in an ordinary quoted path can insert the path itself as text. To make a missing file trigger an error, use a short reference or an unquoted path without spaces.

### Fragment search order

The `prompt_file` setting in [cli_image.json](../cli_image.json) controls the search order. This excerpt shows the project configuration.

```json
{
  "prompt_file": ["prompt_base", "prom", "prom_test"]
}
```

For `/bgrc` the runner checks `prompt_base/bgrc.txt`, then `prom/bgrc.txt`, then `prom_test/bgrc.txt`. The first match wins. If the configuration or key is missing, the default is `prom/`. A legacy single string represents a file path, so short names use its parent directory. Use an array for directories, even for a single directory.

<a id="render"></a>
## 5. Parameterized templates with @render

The [prom/bgrc.txt](../prom/bgrc.txt) template contains `{{color}}`. The runner loads the template and replaces every occurrence of the placeholder. A template can also take several named parameters.

```text
$C = dark pink
$solid = @render(/bgrc, color=$C)
$gradient = @render(/bgrgrc, col1="dark pink", col2="deep blue")
$splash = @render(/bgrsplc, col1="#FF1493", col2="#00008B")
$caption = @render(/tex_blocklogo, text="Hello, world!")
$P = @join($gradient, $caption)
python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/hello
```

This prepares three backgrounds and uses only `$gradient`. Swap the variable in `@join` to switch backgrounds.

| Template | Parameters | Result |
|---|---|---|
| [bgrc](../prom/bgrc.txt) | `color` | Solid matte background |
| [bgrgrc](../prom/bgrgrc.txt) | `col1`, `col2` | Smooth vertical gradient from the first color at the top to the second at the bottom |
| [bgrsplc](../prom/bgrsplc.txt) | `col1`, `col2` | Three to five large paint splashes on white |
| [tex_blocklogo](../prom/tex_blocklogo.txt) | `text` | Lettering in a specific style |

### Create your own template

Save the following line in `prom/card_demo.txt`.

```plain
A {{material}} vase on a {{color}} backdrop. A thin {{color}} stripe runs around the vase.
```

Then use `$P = @render(/card_demo, material="brushed steel", color="deep blue")` in your flow. Both `{{color}}` placeholders receive the same value.

- Parameter names are case-sensitive. `{{ color }}` works like `{{color}}`. Supply each required key exactly once. Missing, unknown, duplicate and empty parameters cause errors.
- Quote a multiword literal such as `color="dark pink"`. For a variable, use `color=$C`.
- The first argument is a short name like `/fragment` or a dynamic name like `"/${T}"`. `@join` alone leaves `{{...}}` placeholders intact.
- Substitution runs once. Assign the result of another directive on a separate line first. Insert finished text with `@join($P, $caption)`.

<a id="random"></a>
## 6. Random choices and colors

### Lists, ranges and complete prompts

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

`@random in` selects one item each time the assignment runs. Selections may repeat. Here `$finish` has three possible values and `$seed` has five (10, 15, 20, 25, 30).

- Single or double quotes at the start of an item protect commas inside it. The outer quotes are removed. The apostrophe in `don't` stays in the word.
- Quoted and unquoted items can share a list. Provide a value between each pair of separators.
- `@random in $A,$B` preserves newlines and commas in both texts. Define both variables first. Their contents are not split again.
- Omit parentheses for a plain random list. `@random in (a,b)` denotes one group of two fragments.
- `-s 42` sets the CLI seed. The runner makes its own random selections independently. To repeat a selection, save the actual expanded command, prompt, seed and inputs.

### @random_color

```text
$C1 = @random_color
$C2 = @random_color
$bg = @render(/bgrgrc, col1=$C1, col2=$C2)
python cli_image.py -M turbo -p "$bg" -s 42 -n ./dest_base/colors/${C1}_${C2}
```

Each call takes no parentheses and draws one of 16,777,216 RGB values. The result uses uppercase `#RRGGBB` with leading zeros, for example `#00ABCD`. Two calls can produce similar or identical colors. The runner passes text to the model, so the rendered shade may vary.

For a fixed palette use `$C = @random in "#FF1493","#191970","#00ABCD"`. To describe a color in words as well, use `$C = "deep pink (#FF1493)"`. To share a color across templates, draw it once and reuse `$C`.

<a id="prefix"></a>
## 7. Selecting files with @prefix

### One random template and one random color description

```text
$C = @random in @prefix("col_")
$color = @join("/${C}")
$bg = @render(/bgrc, color=$color)
$T = @random in @prefix("tex_")
$tx = @render("/${T}", text="Color study")
$P = @join($bg, $tx)
python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/palette/${C}_${T}
```

**Names and contents are different values.** If the runner picks `col_blue`, `$C` contains the string `col_blue`. The next line, `@join("/${C}")`, reads the color description. Pass `$color` to the template and use `$C` in the output name. For `$T`, `@render` loads and fills the template in one step.

### All matches and multiple prefixes

```text
@for B in @prefix("bgr_gray","bgr_copper")
    $bg = @join("/${B}")
    $P = @join("A small white vase.", $bg)
    python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/backgrounds/${B}
@endfor
```

- `@for` visits all matches in sorted order and reports progress. `$B = @random in @prefix("bgr_gray","bgr_copper")` selects one name from the combined list.
- A prefix matches the literal beginning of a filename. For `tex_*` files write `@prefix("tex_")` without the asterisk. Use quoted prefixes containing ASCII letters, digits, underscores or hyphens.
- The runner searches the directories in `prompt_file` without descending into subdirectories. Results omit the `.txt` extension. Overlapping prefixes and directories produce each name once. Loading a name follows the configured directory order.
- No matches cause an error. `@for` builds the list when parsing the flow. `@random` builds it each time the assignment runs. A standalone `$T = @prefix("tex_")` does not select a file.
- Group templates that share the same parameters. The prefix `bgr_` excludes `bgrc`, `bgrgrc` and `bgrsplc`. A broad prefix can mix ready-to-use fragments with templates.

<a id="groups"></a>
## 8. Fragment groups

A group combines related files. A comma inside parentheses adds another fragment to the same prompt. A comma between groups separates alternatives.

### Random group on one line

```text
$style = @random in (/is_foto,/bgr_graygradient), (is_foto,bgr_copperfluid)
$P = @join("A polished stone sphere.", $style)
python cli_image.py -M turbo -p "$P" -s 42
```

The runner selects a group and reads its fragments in order. Leading slashes are optional inside groups. `$style` contains the combined text. Both groups here produce `is_foto` as `$style_name` because the default label comes from the first fragment. Assign custom labels to distinguish them.

### Named groups with random fragments

```text
@for N in 1..3
    $style = @random in
        ("gray", /is_foto, /bgr_graygradient),
        ("mixed", /is_foto, @prefix("bgr_gray","bgr_copper"))
    $P = @join("A polished stone sphere.", $style)
    python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/styles/${N}_${style_name}
@endfor
```

A quoted first item names the group and stays out of the prompt. Use letters, digits, underscores or hyphens without spaces. Each `@prefix` selects one file independently when its group is selected. A group can contain several such selections.

### Visit all groups in order

```text
$B = bgr_graygradient
@for style in
    ("gray", /is_foto, /${B}),
    ("copper", /is_foto, /bgr_copperfluid)
    $P = @join("A polished stone sphere.", $style)
    python cli_image.py -M turbo -p "$P" -s 42 -n ./dest_base/styles/${style_index}_${style_name}
@endfor
```

| Selection method | `$style` | `$style_name` | `$style_index` |
|---|---|---|---|
| Plain list or prefix | Value or name | Not created | Not created |
| Random group | Combined text | Group label | Not created |
| Loop over groups | Combined text | Group label | Position starting at 1 |

The variable name determines the extra names. For example, `@for scene` in group mode creates `$scene_name` and `$scene_index`.

### Writing group expressions

- A multiline header can end with `in`. Write each complete group on one line. Separate groups with commas and omit the trailing comma after the last group.
- Start a single loop group with a slash or label. `@for S in (/a,/b)` loads one combination. `@for S in (a,b)` visits two plain values.
- Groups accept fragment names and prefixes. Variables must resolve to valid names. Groups leave `{{color}}` untouched. To choose between two rendered templates, use `@random in $A,$B`.

<a id="files"></a>
## 9. Image inputs, editing and merging

Replace the sample paths with paths to your images. Use one input for `-e` and an ordered list of references for `-m --files`.

### One input with different step counts

```text
$img = "./src/my photo.jpg"
$name = @file_name($img)
@for steps in 10..30 step 10
    python cli_image.py -e "$img" -p "Render in frosted glass." -s 42 -t $steps -n ./dest_base/edit/${name}_${steps}
@endfor
```

`@file_name($img)` expects a single path variable. It returns `my photo` for `./src/my photo.jpg` and `art.v2` for `art.v2.png`. It does not open the file.

### Random image from a directory

```text
$dir = ./src/artifacts
@for N in 1..5
    $img = @random in @files_in_dir("$dir")
    $name = @file_name($img)
    python cli_image.py -e "$img" -p "Turn the object into ceramic." -s 42 -n ./dest_base/edit/${N}_${name}
@endfor
```

Selections can repeat, so include `$N` in the output name. To edit specific files in sequence, use `@for img in ./src/a.png,./src/b.jpg`. The runner does not support direct iteration with `@for img in @files_in_dir(...)`.

### Set the reference order manually

```text
$subject = "./src/subject 1.png"
$refs = @files("./src/room.jpg", $subject)
python cli_image.py -m --files $refs -p "Place the object from image two in the room from image one." -n ./dest_base/merge/room
```

`@files` collects paths in the specified order without reading their contents. Each entry becomes a separate CLI argument. Pass `$refs` or `"$refs"` as a standalone argument. A list cannot be embedded in text, included in `@join` or appended to `--files=`. For paths without extensions, the CLI uses `output.format` from the configuration during merging.

### All references in a directory

```text
$refs = @files_in_dir("./src/m1")
python cli_image.py -m --files $refs -p "Arrange the reference objects on one table." -n ./dest_base/merge/table
```

`@files_in_dir` collects PNG, JPG and JPEG paths directly in the directory without recursion. It sorts names case-insensitively. Use names like `01_room.jpg` and `02_object.png` to control the order. A missing directory or a directory without supported images causes an error even during `--dry-run`.

### Apply an effect to architecture

```text
$raw = @join(/eff_alien)
$env = @env_effect($raw)
$refs = @files("./src/room.jpg", "./src/object.png")
$P = @join("Apply the effect to the architecture in the first image.", $env)
python cli_image.py -m --files $refs -p "$P" -n ./dest_base/merge/effect
```

`@env_effect` takes one text variable. It removes a leading `EFFECT:` label and surrounding asterisks, then replaces the whole word `subject` with `architecture` regardless of case. The original `$raw` stays unchanged. Preview the result to check that the wording still makes sense.

<a id="recipes"></a>
## 10. Ready-to-use recipes

### Compare two backgrounds under the same conditions

For each pair of colors, generate two images with identical wording, lettering style and seed. Draw the colors in the outer loop. Two commands inside the loop ensure you get both backgrounds every time.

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

### Gradient or splash with matching lettering

This shorter version of [flow_gradient_splash.txt](../flow/flow_gradient_splash.txt) runs three iterations. The original runs 99.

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

**Why make the selection last?** Independent selections could put the word “splash” on a gradient. Instead, build both matching pairs first and choose one complete prompt. Each iteration generates one image. Both templates must exist because the runner reads both before making the choice. The two backgrounds may occur different numbers of times.

### More flows in this project

| File | What it demonstrates |
|---|---|
| [flow_bgrc.txt](../flow/flow_bgrc.txt) | Cycle through the full `col_` palette with the same subject and seed. |
| [flow_is_tex_bgr.txt](../flow/flow_is_tex_bgr.txt) | Combine style, lettering, background and an instruction that ties them together. |
| [flowx_android_col.txt](../flow/flowx_android_col.txt) | Separate the selected color name from its contents and assemble a scene from several parts. Requires additional custom fragment sets. |

<a id="debug"></a>
## 11. Checking and troubleshooting flows

```powershell
python runner_image.py flow/flow_gradient_splash.txt --dry-run
python -m unittest test_runner_image
```

Find the first unexpected assignment in the preview, then inspect the final command. Temporarily reduce long loops to `1..2`. To check variable preparation alone, put `@exit` before the generation command.

```text
$C = @random_color
$bg = @render(/bgrc, color=$C)
@exit
python cli_image.py -M turbo -p "$bg"
```

With `--dry-run` you will see the values of `$C` and `$bg`. The final command will not appear because execution stops at `@exit`. Remove that line before generating the image.

| Symptom | What to check |
|---|---|
| `flow file not found` | Check the extension and the path relative to the runner directory. |
| `undefined variable` | Check capitalization, assignment order, loop scope and braces as in `${N}_text`. |
| `missing '@endfor'` or `unexpected '@endfor'` | Match each loop header with exactly one closing statement. |
| `expected another fragment group` | Follow a header ending in `in` with a group. Remove any comma after the last group. |
| `invalid value list` | Look for consecutive commas or a trailing comma. |
| No prefix matches | Check `prompt_file`, omit the wildcard and inspect filenames directly in each directory. |
| Prompt contains `col_blue` instead of a description | Read the selected name with `$color = @join("/${C}")`. |
| Prompt still contains `{{text}}` | Use `@render` with the `text` parameter to fill the template. |
| Template reports `missing` or `unknown` | Compare the keys with the actual file found. Check the directory search order. |
| `expected one value` | Quote a multiword literal in `@render` or pass a variable. |
| A phrase splits into several items | Quote the whole item in `@random`. For `@for`, assign the phrase to a variable first. |
| `is a file list` | Use a standalone argument as in `--files $refs`. For a single random path use `@random in @files_in_dir(...)`. |
| `command failed with exit code` | The runner launched the command. Read the preceding CLI output and check the inputs, options and model. |
| Repeated output name | Include `${N}`, use `${style_index}` for groups or choose a separate directory for each batch. Seeds may repeat. |

### Return values at a glance

| Purpose | Expression | Result |
|---|---|---|
| One value | `$x = @random in a,b,c` | Text of one item |
| HEX color | `$x = @random_color` | A `#RRGGBB` string |
| Template name | `$x = @random in @prefix("tex_")` | Name without the extension |
| File contents | `$x = @join(/col_blue)` | Fragment text |
| Combined prompt | `$x = @join($A, $B)` | Text with a newline between parts |
| Filled template | `$x = @render(/bgrc, color=$C)` | Text after substitution |
| Random group | `$x = @random in ("a", /is_foto), ("b", /bgr_graygradient)` | Text plus `$x_name` |
| Environment effect | `$x = @env_effect($raw)` | Modified text |
| One path | `$x = @random in @files_in_dir("./src")` | Image path |
| Filename stem | `$x = @file_name($img)` | Name without directory or final extension |
| Multiple paths | `$x = @files("a.png","b.jpg")` | List in the specified order |
| Directory contents | `$x = @files_in_dir("./src")` | Sorted list of paths |

See the [runner tests](../test_runner_image.py) for detailed behavior. The runner and CLI share the lookup logic in [prompt_paths.py](../prompt_paths.py).
