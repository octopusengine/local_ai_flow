import argparse
import json
import random
import sys
from pathlib import Path
from prompt_paths import find_prompt, prompt_entries, resolve_short_prompt

import torch
from PIL import Image
from diffusers import QwenImage21Pipeline


CONFIG_FILE = "cli_image.json"
VERSION = "0.92"

# Keep console output Unicode-safe, especially on Windows terminals.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass

INPUT_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
}

OUTPUT_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
}


# ============================================================
# CONFIG
# ============================================================

def load_config():
    config_path = Path(CONFIG_FILE)

    if not config_path.exists():
        raise FileNotFoundError(
            f"Configuration file not found: {CONFIG_FILE}"
        )

    if not config_path.is_file():
        raise ValueError(
            f"Configuration path is not a file: {CONFIG_FILE}"
        )

    try:
        with config_path.open("r", encoding="utf-8") as f:
            config = json.load(f)

    except json.JSONDecodeError as e:
        raise ValueError(
            f"Invalid JSON in {CONFIG_FILE}: "
            f"line {e.lineno}, column {e.colno}: {e.msg}"
        ) from e

    if not isinstance(config, dict):
        raise ValueError(
            f"Configuration root must be a JSON object: "
            f"{CONFIG_FILE}"
        )

    return config


def get_required_config(config, key):
    value = config.get(key)

    if value is None:
        raise ValueError(
            f"Missing required configuration value: '{key}'"
        )

    return value


# ============================================================
# SEED
# ============================================================

def get_seed(seed, index):
    if seed is not None:
        return seed + index

    return random.randint(0, 2**32 - 1)


# ============================================================
# PATHS
# ============================================================

def get_edit_output_name(path, suffix="e"):
    """
    PICT1325.jpg -> PICT1325_e.jpg   (default)
    PICT1325.jpg -> PICT1325_j.jpg   (with -x j)

    The suffix is inserted before the file extension.
    """

    suffix = str(suffix).strip().lstrip("_")

    if not suffix:
        raise ValueError("Edit suffix cannot be empty.")

    return Path(
        f"{path.stem}_{suffix}{path.suffix.lower()}"
    )


def is_already_edited(path, suffix="e"):
    """
    image_e.png -> True   (default)
    image_j.png -> False  (when suffix is 'e')
    """

    suffix = str(suffix).strip().lstrip("_")

    if not suffix:
        return False

    return path.stem.lower().endswith(f"_{suffix.lower()}")


def get_output_path(output_name, output_format, index, num_images):
    """Build output path; omit _1 when only one image is requested."""
    if num_images == 1:
        return Path(f"{output_name}.{output_format}")
    return Path(f"{output_name}{index + 1}.{output_format}")


def validate_input_image(path):
    if not path.exists():
        raise FileNotFoundError(
            f"Input image not found: {path}"
        )

    if not path.is_file():
        raise ValueError(
            f"Input path is not a file: {path}"
        )

    if path.suffix.lower() not in INPUT_EXTENSIONS:
        raise ValueError(
            f"Unsupported input image format: "
            f"{path.suffix}. "
            f"Supported: PNG, JPG, JPEG"
        )


# ============================================================
# IMAGE IO
# ============================================================

def load_image(path):
    """
    Načte obrázek a normalizuje ho na RGB.

    Model tak dostává konzistentní vstup
    bez ohledu na původní PNG/JPEG režim.
    """

    try:
        with Image.open(path) as image:
            image.load()

            return image.convert("RGB")

    except Exception as e:
        raise RuntimeError(
            f"Cannot load image '{path}': {e}"
        ) from e


def parse_overwrite(value):
    """Accept JSON booleans and the strings true/false."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in {"true", "false"}:
        return value.strip().lower() == "true"
    raise ValueError('output.overwrite must be true or false (boolean or string)')


def save_image(image, output_path, overwrite=True):
    """Save an image, appending -d before its extension on collisions."""
    output_path = Path(output_path)
    suffix = output_path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        image = image.convert("RGB")
        options = dict(format="JPEG", quality=95, optimize=True)
    elif suffix == ".png":
        if image.mode not in {"RGB", "RGBA"}:
            image = image.convert("RGBA")
        options = dict(format="PNG", optimize=True)
    else:
        raise ValueError(f"Unsupported output format: {suffix}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            # Exclusive creation also protects against simultaneous writers.
            destination = output_path.open("wb" if overwrite else "xb")
        except FileExistsError:
            output_path = output_path.with_name(
                f"{output_path.stem}-d{output_path.suffix}"
            )
            continue
        try:
            with destination:
                image.save(destination, **options)
        except BaseException:
            if not overwrite:
                output_path.unlink(missing_ok=True)
            raise
        return output_path


# ============================================================
# DEVICE / DTYPE
# ============================================================

def validate_device(device):

    if device == "mps":

        if not torch.backends.mps.is_available():
            raise RuntimeError(
                "MPS is not available on this system."
            )

    elif device == "cuda":

        if not torch.cuda.is_available():
            raise RuntimeError(
                "CUDA is not available on this system."
            )

    elif device != "cpu":

        raise ValueError(
            f"Unsupported device: {device}. "
            f"Supported: mps, cuda, cpu"
        )


def get_dtype(dtype_name):

    dtype_map = {
        "float32": torch.float32,
        "float16": torch.float16,
        "bfloat16": torch.bfloat16,
    }

    if dtype_name not in dtype_map:
        raise ValueError(
            f"Unsupported dtype: {dtype_name}. "
            f"Supported: {', '.join(dtype_map.keys())}"
        )

    return dtype_map[dtype_name]


# ============================================================
# MODEL
# ============================================================

def load_pipeline(
    model_path,
    dtype,
    device,
    steps=None,
):

    print("Loading model...")

    pipe = QwenImage21Pipeline.from_pretrained(
        model_path,
        dtype=dtype,
    )

    if steps is not None and (
        pipe.config.sample_sigmas is not None
        and len(pipe.config.sample_sigmas) != steps
    ):
        # A checkpoint's sample_sigmas (e.g. Turbo's 8-step grid) takes
        # precedence over num_inference_steps. Let an explicit -t override it.
        pipe.register_to_config(sample_sigmas=None)

    pipe = pipe.to(device)

    print("Model loaded.")
    print()

    return pipe


# ============================================================
# PIPELINE OPERATIONS
# ============================================================

def generate_image(
    pipe,
    prompt,
    width,
    height,
    steps,
    generator,
):

    result = pipe(
        prompt=prompt,
        width=width,
        height=height,
        num_inference_steps=steps,
        generator=generator,
    )

    return result.images[0]


def build_sigmas(steps, strength):
    """
    Map our user-facing strength (0..1) to a Qwen sigma schedule.

    QwenImage21Pipeline has no native `strength` argument. It does expose
    custom `sigmas`, so strength is implemented as a Qwen-specific control
    over the initial denoising sigma.

    strength=1.0 -> default Qwen schedule
    lower strength -> lower initial sigma / weaker stochastic variation

    This is not the classic Stable Diffusion img2img strength parameter.
    """

    if strength is None or strength == 1.0:
        return None

    if not 0.0 <= strength <= 1.0:
        raise ValueError("strength must be between 0.0 and 1.0")

    final_sigma = 1.0 / steps
    start_sigma = max(float(strength), final_sigma)

    return torch.linspace(
        start_sigma,
        final_sigma,
        steps,
        dtype=torch.float32,
    ).tolist()


def edit_image(
    pipe,
    prompt,
    input_image,
    steps,
    strength,
    generator,
    width=None,
    height=None,
):
    sigmas = build_sigmas(steps, strength)

    kwargs = {
        "prompt": prompt,
        "image": input_image,
        "generator": generator,
    }

    if width is not None:
        kwargs["width"] = width
    if height is not None:
        kwargs["height"] = height

    if sigmas is None:
        kwargs["num_inference_steps"] = steps
    else:
        # QwenImage21Pipeline requires num_inference_steps=None
        # when a custom sigma schedule is supplied.
        kwargs["sigmas"] = sigmas

    result = pipe(**kwargs)

    return result.images[0]


def merge_images(
    pipe,
    prompt,
    input_images,
    width,
    height,
    steps,
    strength,
    generator,
):
    """
    Multi-reference generation.

    input_images je seznam PIL.Image objektů.
    """

    sigmas = build_sigmas(steps, strength)

    kwargs = {
        "prompt": prompt,
        "image": input_images,
        "width": width,
        "height": height,
        "generator": generator,
    }

    if sigmas is None:
        kwargs["num_inference_steps"] = steps
    else:
        kwargs["sigmas"] = sigmas

    result = pipe(**kwargs)

    return result.images[0]


# ============================================================
# ARGUMENTS
# ============================================================

def select_merge_inputs(files, src_dir, output_format):
    """Resolve explicit references in order, or use the legacy source directory."""
    if files is not None:
        input_files = []
        for filename in files:
            path = Path(filename)
            if not path.suffix:
                path = Path(f"{path}.{output_format}")
            validate_input_image(path)
            input_files.append(path)
    else:
        if not src_dir.exists():
            raise FileNotFoundError(f"Source directory not found: {src_dir}")
        if not src_dir.is_dir():
            raise ValueError(f"Source path is not a directory: {src_dir}")
        input_files = sorted(
            path for path in src_dir.iterdir()
            if path.is_file() and path.suffix.lower() in INPUT_EXTENSIONS
            and not is_already_edited(path)
        )
    if not input_files:
        raise FileNotFoundError("No input images found for merge")
    if len(input_files) > 10:
        raise ValueError("Qwen-Image supports up to 10 reference images.")
    return input_files


def orient_dimensions(width, height, orientation):
    """Swap dimensions when needed; square images keep their size."""
    if (orientation == "portrait" and width > height) or (
        orientation == "landscape" and height > width
    ):
        return height, width
    return width, height


def create_parser():

    parser = argparse.ArgumentParser(
        description=(
            f"Generate or edit images using Qwen-Image "
            f"(version {VERSION})"
        )
    )

    parser.add_argument(
        "-N",
        type=int,
        default=None,
        help="Number of images to generate/edit (default: 1)",
    )

    parser.add_argument(
        "-p",
        "--prompt",
        default=None,
        help=(
            "Prompt text or path to a text file. "
            "If omitted, use prompt_file from config."
        ),
    )

    parser.add_argument(
        "-b",
        "--base",
        default=None,
        help=(
            "Base prompt text or path to a text file. "
            "Prepended to the prompt with a blank line when provided."
        ),
    )

    parser.add_argument(
        "-f",
        "--file",
        default=None,
        help="Base filename for generated output files",
    )

    parser.add_argument(
        "--files", nargs="+", default=None, metavar="IMAGE",
        help="Ordered input images for -m (default: all eligible images in ./src)",
    )

    parser.add_argument(
        "-n",
        "--name",
        default=None,
        help="Override output.name from config",
    )

    parser.add_argument(
        "-s",
        "--seed",
        type=int,
        default=None,
        help="Override seed from config",
    )

    parser.add_argument(
        "-t",
        "--steps",
        type=int,
        default=None,
        help="Override number of inference steps",
    )

    parser.add_argument(
        "-r",
        "--strength",
        type=float,
        default=None,
        metavar="0..1",
        help="Override edit strength (0.0-1.0)",
    )

    parser.add_argument(
        "-W",
        "--width",
        type=int,
        default=None,
        help="Override generation width",
    )

    parser.add_argument(
        "-H",
        "--height",
        type=int,
        default=None,
        help="Override generation height",
    )

    orientation = parser.add_mutually_exclusive_group()
    orientation.add_argument(
        "-P", "--portrait", dest="orientation", action="store_const", const="portrait",
        help="Swap final width/height if needed for portrait (squares unchanged; config is not modified)",
    )
    orientation.add_argument(
        "-L", "--landscape", dest="orientation", action="store_const", const="landscape",
        help="Swap final width/height if needed for landscape (squares unchanged; config is not modified)",
    )

    parser.add_argument(
        "-e",
        "--edit",
        type=str,
        default=None,
        metavar="IMAGE",
        help="Edit a specific input image",
    )

    parser.add_argument(
        "-a",
        "--all",
        action="store_true",
        help="Edit all PNG/JPG/JPEG images from the configured source to destination",
    )

    parser.add_argument(
        "--src",
        default=None,
        metavar="DIR",
        help="Override input.source for --all (default: ./src)",
    )

    parser.add_argument(
        "--dest",
        default=None,
        metavar="DIR",
        help="Override output.destination for --all (default: ./dest)",
    )

    parser.add_argument(
        "-x",
        "--suffix",
        default="e",
        help="Suffix for --all output filenames before extension (default: e)",
    )

    parser.add_argument(
        "-m",
        "--merge",
        action="store_true",
        help="Combine all PNG/JPG/JPEG images from ./src into one generated image",
    )

    parser.add_argument(
        "-M",
        "--model",
        choices=("turbo",),
        default=None,
        help="Use the Qwen-Image-2.1-Turbo model (default: configured model)",
    )

    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {VERSION}",
    )

    return parser


# ============================================================
# MAIN
# ============================================================

def _text_quality_score(text):
    """Score text only for obvious encoding artefacts, not valid Czech letters."""
    if not text:
        return 0.0

    # Do NOT flag ordinary Czech letters such as š/ž as suspicious.
    suspicious = ("Ã", "Â", "â€", "ðŸ", "Ð", "Ñ", "�", "Å¾", "Å¥", "Ä�", "Ä�", "Ä›", "Å¯")
    bad = sum(text.count(marker) for marker in suspicious)
    bad += text.count("�") * 10
    printable = sum(ch.isprintable() or ch in "\n\r\t" for ch in text)
    ratio = printable / max(len(text), 1)
    return ratio - (bad / max(len(text), 1)) * 3.0


def _try_repair_mojibake(text):
    """Repair only when a legacy-encoding round-trip clearly improves mojibake."""
    # If the text contains no common mojibake signatures, leave it untouched.
    markers = ("Ã", "Â", "â€", "ðŸ", "Å¾", "Å¥", "Ä�", "Ä›", "Å¯", "�")
    if not any(marker in text for marker in markers):
        return text

    candidates = [text]
    for source_encoding in ("cp1252", "latin1", "mac_roman"):
        try:
            repaired = text.encode(source_encoding).decode("utf-8")
            candidates.append(repaired)
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    best = max(candidates, key=_text_quality_score)
    return best if _text_quality_score(best) > _text_quality_score(text) else text


def resolve_text_or_file(value, prompt_sources=None):
    """Safely distinguish literal text from an existing prompt/base file."""
    if value is None:
        return False, None

    if prompt_sources is not None:
        short_path = resolve_short_prompt(value, prompt_sources, Path(__file__).resolve().parent)
        if short_path is not None:
            return True, short_path

    value = str(value)

    # Multiline values are literal text, never filesystem paths.
    if "\n" in value or "\r" in value:
        return False, None

    try:
        candidate = Path(value)
        try:
            return candidate.is_file(), candidate if candidate.is_file() else None
        except OSError:
            # Includes [Errno 63] File name too long.
            return False, None
    except (OSError, ValueError):
        return False, None


def read_prompt_file(path):
    """Read prompt text safely across Windows, Linux and macOS.

    UTF-8 is authoritative whenever valid. This is important because Czech
    diacritics are valid Unicode and must never be reinterpreted as MacRoman.
    Legacy encodings are tried only when the bytes are not valid UTF-8.
    Returns: (text, encoding_description)
    """
    path = Path(path)
    data = path.read_bytes()

    # A BOM explicitly identifies UTF-8; honour it and never score/reinterpret it.
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig").strip(), "utf-8-sig"

    # Valid UTF-8 always wins. Do not compare it against legacy decodings:
    # that heuristic previously turned Czech characters into MacRoman mojibake.
    try:
        text = data.decode("utf-8")
        repaired = _try_repair_mojibake(text)
        if repaired != text:
            return repaired.strip(), "utf-8 -> repaired obvious mojibake"
        return text.strip(), "utf-8"
    except UnicodeDecodeError:
        pass

    # If the file is not UTF-8, try common Czech/Windows encodings first.
    for encoding in ("cp1250", "cp1252", "mac_roman"):
        try:
            text = data.decode(encoding)
            repaired = _try_repair_mojibake(text)
            if repaired != text:
                return repaired.strip(), f"{encoding} -> repaired obvious mojibake"
            return text.strip(), encoding
        except UnicodeDecodeError:
            continue

    raise UnicodeError(
        f"Cannot decode prompt file '{path}'. "
        "Save it as UTF-8 (recommended), or use CP1250/CP1252/MacRoman."
    )


def main():

    parser = create_parser()

    args = parser.parse_args()

    if args.files is not None and not args.merge:
        parser.error("--files requires -m/--merge")

    # --------------------------------------------------------
    # CLI validation
    # --------------------------------------------------------

    active_modes = sum(
        [
            args.edit is not None,
            args.all,
            args.merge,
        ]
    )

    if active_modes > 1:
        parser.error(
            "-e/--edit, -a/--all and "
            "-m/--merge are mutually exclusive"
        )

    if args.N is not None and args.N < 1:
        parser.error(
            "-N must be at least 1"
        )

    if args.steps is not None and args.steps < 1:
        parser.error(
            "-t/--steps must be at least 1"
        )

    if args.width is not None and args.width < 1:
        parser.error(
            "-W/--width must be at least 1"
        )

    if args.height is not None and args.height < 1:
        parser.error(
            "-H/--height must be at least 1"
        )

    if args.strength is not None and not 0.0 <= args.strength <= 1.0:
        parser.error(
            "--strength must be between 0.0 and 1.0"
        )

    if not args.suffix.strip().lstrip("_"):
        parser.error(
            "-x/--suffix cannot be empty"
        )

    # --------------------------------------------------------
    # Config
    # --------------------------------------------------------

    config = load_config()

    model_path = Path(
        get_required_config(
            config,
            "model",
        )
    )

    # Default to the configured model. Turbo is expected in a sibling folder.
    if args.model == "turbo":
        model_path = model_path.parent / "Qwen-Image-2.1-Turbo"

    prompt_sources = get_required_config(config, "prompt_file")
    prompt_entries(prompt_sources, Path.cwd())

    input_config = config.get(
        "input",
        {},
    )

    output_config = config.get(
        "output",
        {},
    )

    src_dir = Path(
        args.src if args.src is not None else input_config.get("source", "./src")
    )
    dest_dir = Path(
        args.dest if args.dest is not None else output_config.get("destination", "./dest")
    )

    generation_config = config.get(
        "generation",
        {},
    )

    # --------------------------------------------------------
    # Model path
    # --------------------------------------------------------

    if not model_path.exists():
        raise FileNotFoundError(
            f"Model path not found: {model_path}"
        )

    if not model_path.is_dir():
        raise ValueError(
            f"Model path is not a directory: {model_path}"
        )

    # --------------------------------------------------------
    # Prompt
    # --------------------------------------------------------

    if args.prompt is not None:
        prompt_is_file, prompt_arg = resolve_text_or_file(args.prompt, prompt_sources)

        if prompt_is_file:
            prompt, prompt_encoding = read_prompt_file(prompt_arg)
            if not prompt:
                raise ValueError(
                    f"Prompt file is empty: {prompt_arg}"
                )
        else:
            prompt = str(args.prompt).strip()

        if not prompt:
            raise ValueError("Prompt cannot be empty.")
    else:
        prompt_root = Path(__file__).resolve().parent if isinstance(prompt_sources, list) else Path.cwd()
        prompt_file = find_prompt(prompt_sources, prompt_root)
        prompt, prompt_encoding = read_prompt_file(prompt_file)

        if not prompt:
            raise ValueError(
                f"Prompt file is empty: {prompt_file}"
            )

    if args.base is not None:
        base_is_file, base_arg = resolve_text_or_file(args.base, prompt_sources)

        if base_is_file:
            base_prompt, base_encoding = read_prompt_file(base_arg)
            if not base_prompt:
                raise ValueError(
                    f"Base prompt file is empty: {base_arg}"
                )
        else:
            base_prompt = str(args.base).strip()

        if not base_prompt:
            raise ValueError("Base prompt cannot be empty.")

        prompt = f"{base_prompt}\n\n{prompt}"

    # --------------------------------------------------------
    # Generation config
    # --------------------------------------------------------

    width = generation_config.get(
        "width",
        1024,
    )

    height = generation_config.get(
        "height",
        1024,
    )

    steps_key = (
        "num_inference_steps_turbo"
        if args.model == "turbo"
        else "num_inference_steps"
    )
    num_inference_steps = generation_config.get(
        steps_key,
        8 if args.model == "turbo" else 30,
    )

    config_seed = generation_config.get(
        "seed",
        None,
    )

    config_strength = generation_config.get(
        "strength",
        1.0,
    )

    # --------------------------------------------------------
    # Validate generation config
    # --------------------------------------------------------

    if not isinstance(width, int) or width < 1:
        raise ValueError(
            f"Invalid generation.width: {width}"
        )

    if not isinstance(height, int) or height < 1:
        raise ValueError(
            f"Invalid generation.height: {height}"
        )

    if (
        not isinstance(
            num_inference_steps,
            int,
        )
        or num_inference_steps < 1
    ):
        raise ValueError(
            f"generation.{steps_key} "
            "must be an integer >= 1"
        )

    if (
        not isinstance(config_strength, (int, float))
        or not 0.0 <= float(config_strength) <= 1.0
    ):
        raise ValueError(
            "generation.strength must be between 0.0 and 1.0"
        )

    strength = float(config_strength)

    # --------------------------------------------------------
    # CLI overrides
    # --------------------------------------------------------

    num_images = (
        args.N
        if args.N is not None
        else 1
    )

    overwrite = parse_overwrite(output_config.get("overwrite", True))

    output_name = output_config.get(
        "name",
        "output",
    )

    output_format = output_config.get(
        "format",
        "png",
    )

    output_format = (
        output_format
        .lower()
        .lstrip(".")
    )

    seed = (
        args.seed
        if args.seed is not None
        else config_seed
    )

    if args.steps is not None:
        num_inference_steps = args.steps

    if args.width is not None:
        width = args.width

    if args.height is not None:
        height = args.height

    width, height = orient_dimensions(width, height, args.orientation)
    edit_dimensions = (
        {"width": width, "height": height}
        if args.orientation is not None or args.width is not None or args.height is not None
        else {}
    )

    if args.strength is not None:
        strength = args.strength

    if args.file is not None:
        output_name = args.file

    if args.name is not None:
        output_name = args.name

    # --------------------------------------------------------
    # Validate output
    # --------------------------------------------------------

    if output_format not in {
        "png",
        "jpg",
        "jpeg",
    }:
        raise ValueError(
            f"Unsupported output.format: "
            f"{output_format}. "
            f"Supported: png, jpg, jpeg"
        )

    if not output_name:
        raise ValueError(
            "Output name cannot be empty."
        )

    output_display_name = (
        f"{output_name}.{output_format}"
        if num_images == 1
        else f"{output_name}1.{output_format}"
    )

    # --------------------------------------------------------
    # Device / dtype
    # --------------------------------------------------------

    device = config.get(
        "device",
        "mps",
    )

    dtype_name = config.get(
        "dtype",
        "bfloat16",
    )

    validate_device(device)

    dtype = get_dtype(
        dtype_name
    )

    # --------------------------------------------------------
    # Determine mode
    #
    # Editing is activated ONLY explicitly by:
    #   -m / --merge
    #   -a / --all
    #   -e / --edit
    #
    # input.edit_file is only the default input path for -e;
    # it must never activate edit mode by itself.
    # --------------------------------------------------------

    config_edit_file = input_config.get(
        "edit_file"
    )

    if args.merge:

        mode = "MERGE"

    elif args.all:

        mode = "EDIT ALL"

    elif args.edit is not None:

        mode = "EDIT"

    else:

        mode = "GENERATE"

    merge_mode = mode == "MERGE"
    all_mode = mode == "EDIT ALL"
    edit_mode = mode == "EDIT"

    # --------------------------------------------------------
    # Input directories
    # --------------------------------------------------------

    input_files = []

    # ========================================================
    # MERGE
    # ========================================================

    if merge_mode:

        input_files = select_merge_inputs(args.files, Path("./src"), output_format)

    # ========================================================
    # EDIT ALL
    # ========================================================

    elif all_mode:

        if not src_dir.exists():
            raise FileNotFoundError(
                f"Source directory not found: {src_dir}"
            )

        if not src_dir.is_dir():
            raise ValueError(
                f"Source path is not a directory: {src_dir}"
            )

        dest_dir.mkdir(parents=True, exist_ok=True)

        input_files = sorted(
            path for path in src_dir.iterdir()
            if path.is_file() and path.suffix.lower() in INPUT_EXTENSIONS
            and not is_already_edited(path)
        )

        if not input_files:
            raise FileNotFoundError(f"No input images found in {src_dir}")

    # ========================================================
    # EDIT SINGLE
    # ========================================================

    elif edit_mode:

        edit_file = args.edit if args.edit is not None else config_edit_file
        if not edit_file:
            raise ValueError("No edit image specified.")
        input_path = Path(edit_file)
        validate_input_image(input_path)
        input_files = [input_path]

    # ========================================================
    # DISPLAY CONFIGURATION
    # ========================================================

    print()
    print("========================================")
    print("Qwen-Image")
    print(f"Version: {VERSION}")
    print("========================================")

    print(
        f"Mode:   {mode}"
    )

    print(
        f"Model:  {model_path}"
    )
    print(
        f"Model variant: {'turbo' if args.model == 'turbo' else 'default'}"
    )

    print(
        f"Device: {device}"
    )

    print(
        f"Dtype:  {dtype_name}"
    )

    print()

    print("Generation:")

    print(
        f"  Steps: {num_inference_steps}"
    )

    print(
        "  Seed:  "
        f"{seed if seed is not None else 'random'}"
    )

    print(
        f"  Strength: {strength}"
    )

    print(
        f"  Size:  {width}x{height}"
    )

    if merge_mode:

        print(
            f"  Input:  {input_files if args.files else Path('./src')}"
        )

        print(
            f"  Images: {len(input_files)}"
        )

        print(
            f"  Output: {output_display_name}"
        )

    elif all_mode:

        print(
            f"  Input:  {src_dir}"
        )

        print(
            f"  Output: {dest_dir}"
        )

        print(
            f"  Suffix: _{args.suffix.strip().lstrip('_')}"
        )

        print(
            f"  Files:  {len(input_files)}"
        )

    elif edit_mode:

        print(
            f"  Input:  {input_files[0]}"
        )

        print(
            f"  Output: {output_display_name}"
        )

    else:

        print(
            f"  Output: {output_display_name}"
        )

    if mode == "GENERATE" and strength != 1.0:
        print(
            "  Note: strength is ignored in normal text-to-image mode."
        )

    print(
        "========================================"
    )

    print()

    print("Prompt:")
    print(prompt)
    print()

    # ========================================================
    # LOAD MODEL
    # ========================================================

    pipe = load_pipeline(
        model_path,
        dtype,
        device,
        steps=num_inference_steps,
    )

    # ========================================================
    # MERGE
    # ========================================================

    if merge_mode:

        print(
            f"Loading {len(input_files)} "
            f"reference image(s)..."
        )

        reference_images = []

        for index, input_path in enumerate(
            input_files
        ):

            print(
                f"  <image{index + 1}> "
                f"{input_path.name}"
            )

            reference_images.append(
                load_image(input_path)
            )

        print()

        success_count = 0

        for i in range(num_images):

            current_seed = get_seed(
                seed,
                i,
            )

            output_path = get_output_path(
                output_name, output_format, i, num_images
            )

            print(
                f"[{i + 1}/{num_images}] "
                f"Merging {len(reference_images)} "
                f"reference images..."
            )

            print(
                f"  Seed: {current_seed}"
            )

            print(
                f"  Output: {output_path}"
            )

            try:

                generator = torch.Generator(
                    device=device
                ).manual_seed(
                    current_seed
                )

                result_image = merge_images(
                    pipe=pipe,
                    prompt=prompt,
                    input_images=reference_images,
                    width=width,
                    height=height,
                    steps=num_inference_steps,
                    strength=strength,
                    generator=generator,
                )

                output_path = save_image(
                    result_image, output_path, overwrite=overwrite,
                )
                print(f"  Saved: {output_path}")

                success_count += 1

                print(
                    "  Done."
                )

            except KeyboardInterrupt:

                print()
                print(
                    "Interrupted by user."
                )

                raise

            except Exception as e:

                print(
                    f"  ERROR: {e}"
                )

            print()

        print(
            f"Done. Generated "
            f"{success_count}/{num_images} "
            f"merged image(s)."
        )

        if success_count != num_images:
            sys.exit(1)

        return

    # ========================================================
    # EDIT ALL
    # ========================================================

    if all_mode:

        success_count = 0
        error_count = 0

        print(
            f"Processing {len(input_files)} image(s)..."
        )

        print()

        for index, input_path in enumerate(
            input_files
        ):

            print(
                f"[{index + 1}/{len(input_files)}] "
                f"{input_path.name}"
            )

            # In EDIT ALL, an explicitly supplied seed is kept
            # identical for every source image. If no seed is supplied,
            # each image receives its own random seed.
            current_seed = (
                seed
                if seed is not None
                else get_seed(None, index)
            )

            output_path = (
                dest_dir
                / get_edit_output_name(
                    input_path,
                    args.suffix,
                )
            )

            print(
                f"  Seed: {current_seed}"
            )

            print(
                f"  Output: {output_path}"
            )

            try:

                generator = torch.Generator(
                    device=device
                ).manual_seed(
                    current_seed
                )

                input_image = load_image(
                    input_path
                )

                result_image = edit_image(
                    pipe=pipe,
                    prompt=prompt,
                    input_image=input_image,
                    steps=num_inference_steps,
                    strength=strength,
                    generator=generator,
                    **edit_dimensions,
                )

                output_path = save_image(
                    result_image, output_path, overwrite=overwrite,
                )
                print(f"  Saved: {output_path}")

                success_count += 1

                print(
                    "  Done."
                )

            except KeyboardInterrupt:

                print()
                print(
                    "Interrupted by user."
                )

                raise

            except Exception as e:

                error_count += 1

                print(
                    f"  ERROR: {e}"
                )

            print()

        print(
            "========================================"
        )

        print(
            "Finished"
        )

        print(
            "========================================"
        )

        print(
            f"Successful: {success_count}"
        )

        print(
            f"Errors:     {error_count}"
        )

        print(
            f"Total:      {len(input_files)}"
        )

        print(
            "========================================"
        )

        if error_count > 0:
            sys.exit(1)

        return

    # ========================================================
    # EDIT SINGLE
    # ========================================================

    if edit_mode:

        input_path = input_files[0]

        print(
            f"Input: {input_path}"
        )

        input_image = load_image(
            input_path
        )

        print(
            f"Input size: "
            f"{input_image.width}x"
            f"{input_image.height}"
        )

        print()

        success_count = 0

        for i in range(num_images):

            current_seed = get_seed(
                seed,
                i,
            )

            output_path = get_output_path(
                output_name, output_format, i, num_images
            )

            print(
                f"[{i + 1}/{num_images}] "
                f"Editing..."
            )

            print(
                f"  Seed: {current_seed}"
            )

            print(
                f"  Output: {output_path}"
            )

            try:

                generator = torch.Generator(
                    device=device
                ).manual_seed(
                    current_seed
                )

                result_image = edit_image(
                    pipe=pipe,
                    prompt=prompt,
                    input_image=input_image,
                    steps=num_inference_steps,
                    strength=strength,
                    generator=generator,
                    **edit_dimensions,
                )

                output_path = save_image(
                    result_image, output_path, overwrite=overwrite,
                )
                print(f"  Saved: {output_path}")

                success_count += 1

                print(
                    "  Done."
                )

            except KeyboardInterrupt:

                print()
                print(
                    "Interrupted by user."
                )

                raise

            except Exception as e:

                print(
                    f"  ERROR: {e}"
                )

            print()

        print(
            f"Done. Generated "
            f"{success_count}/{num_images} "
            f"image(s)."
        )

        if success_count != num_images:
            sys.exit(1)

        return

    # ========================================================
    # NORMAL GENERATION
    # ========================================================

    success_count = 0

    for i in range(num_images):

        current_seed = get_seed(
            seed,
            i,
        )

        output_path = get_output_path(
            output_name, output_format, i, num_images
        )

        print(
            f"[{i + 1}/{num_images}] "
            f"Generating..."
        )

        print(
            f"  Seed: {current_seed}"
        )

        print(
            f"  Output: {output_path}"
        )

        try:

            generator = torch.Generator(
                device=device
            ).manual_seed(
                current_seed
            )

            result_image = generate_image(
                pipe=pipe,
                prompt=prompt,
                width=width,
                height=height,
                steps=num_inference_steps,
                generator=generator,
            )

            output_path = save_image(
                result_image, output_path, overwrite=overwrite,
            )
            print(f"  Saved: {output_path}")

            success_count += 1

            print(
                "  Done."
            )

        except KeyboardInterrupt:

            print()
            print(
                "Interrupted by user."
            )

            raise

        except Exception as e:

            print(
                f"  ERROR: {e}"
            )

        print()

    print(
        f"Done. Generated "
        f"{success_count}/{num_images} "
        f"image(s)."
    )

    if success_count != num_images:
        sys.exit(1)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print()
        print("Stopped.")

    except Exception as e:
        print()
        print(
            f"ERROR: {e}",
            file=sys.stderr,
        )
        sys.exit(1)
