"""Search, filter, extract, preview, and browse SC2 CASC resources."""

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

import workpaths
from project_root import project_root

ROOT = project_root()
DEFAULT_STORMEX = ROOT / "tools" / "stormex"
PREVIEW_EXTS = ".dds,.tga"  # what preview converts when --ext is not given
GALLERY_STYLE = (
    "body{background:#111;color:#ddd;font:14px sans-serif}"
    "figure{display:inline-block;margin:8px;text-align:center}"
    "img{max-width:96px;max-height:96px;image-rendering:pixelated}"
)
GALLERY_HEAD = (
    f'<!doctype html><meta charset="utf-8"><title>SC2 resources</title><style>{GALLERY_STYLE}</style>'
    "<h1>SC2 resources</h1>"
)


def default_sc2() -> Path:
    return workpaths.path("SC2_INSTALL")


def default_out() -> Path:
    return workpaths.path("SC2RES")


def find_stormex() -> Path:
    value = os.environ.get("STORMEX")
    if value:
        return Path(value)
    if DEFAULT_STORMEX.exists():
        return DEFAULT_STORMEX
    found = shutil.which("stormex")
    if found:
        return Path(found)
    sys.exit("stormex not found. Set STORMEX or place it at tools/stormex.")


def find_sc2() -> Path:
    value = os.environ.get("SC2_PATH")
    if value:
        return Path(value)
    install = default_sc2()
    if install.exists():
        return install
    sys.exit("SC2 install not found. Set SC2_PATH.")


def exts_from(value: str | None) -> tuple[str, ...] | None:
    """The extensions a comma list names, lower case with a dot. None: the list is empty or not given."""
    if not value:
        return None
    return tuple("." + part.strip().lower().lstrip(".") for part in value.split(",") if part.strip())


def run_stormex(args: list[str]) -> subprocess.CompletedProcess[str]:
    """Run stormex on the game's storage. A failure ends the program with stormex's exit status and its errors."""
    cmd = [str(find_stormex()), "-S", str(find_sc2()), *args]
    try:
        return subprocess.run(cmd, text=True, capture_output=True, check=True)
    except subprocess.CalledProcessError as error:
        sys.stderr.write(error.stderr)
        sys.exit(error.returncode)


def parse_paths(text: str, exts: tuple[str, ...] | None = None) -> list[str]:
    result = []
    for line in text.splitlines():
        path = line.strip()
        if not path:
            continue
        if exts and not path.lower().endswith(exts):
            continue
        result.append(path)
    return result


def output_dir(args: argparse.Namespace, name: str) -> Path:
    root = Path(args.out).expanduser() if args.out else default_out() / name
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def list_command(args: argparse.Namespace) -> None:
    search = []
    if args.regex:
        search = ["-i", args.regex]
    elif args.pattern:
        search = ["-s", args.pattern]
    proc = run_stormex([*search, "-l"])
    paths = parse_paths(proc.stdout, exts_from(args.ext))
    if args.limit:
        paths = paths[: args.limit]
    if args.json:
        print(json.dumps(paths, indent=2))
    else:
        for path in paths:
            print(path)


def extract_command(args: argparse.Namespace) -> None:
    out = output_dir(args, "extract")
    search = ["-s", Path(args.pattern.replace("\\", "/")).name] if args.exact else ["-s", args.pattern]
    run_stormex([*search, "-x", "-o", str(out)])
    print(out)


def convert_file(source: Path, target: Path) -> None:
    with Image.open(source) as opened:
        image = opened.convert("RGBA")
        Image.alpha_composite(Image.new("RGBA", image.size, "#202020"), image).convert("RGB").save(target)


def preview_command(args: argparse.Namespace) -> None:
    out = output_dir(args, "preview")
    tmp_root = default_out() / "tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)
    converted = []
    with tempfile.TemporaryDirectory(prefix="sc2res-", dir=str(tmp_root)) as tmp:
        raw = Path(tmp)
        run_stormex(["-s", args.pattern, "-x", "-o", str(raw)])
        wanted = exts_from(args.ext or PREVIEW_EXTS)
        if wanted is None:
            sys.exit(f"preview: no extension in {args.ext!r}")
        files = sorted(p for p in raw.rglob("*") if p.is_file() and p.name.lower().endswith(wanted))
        if args.limit:
            files = files[: args.limit]
        for source in files:
            name = source.name.rsplit(".", 1)[0] + ".png"
            target = out / name
            try:
                convert_file(source, target)
            except Exception as exc:  # a file Pillow cannot read is named and left; the others are converted
                sys.stderr.write(f"skip {source}: {exc}\n")
                continue
            converted.append(target)
            print(target)
    if args.html and converted:
        write_gallery(converted, out / "index.html")
        print(out / "index.html")


def write_gallery(paths: list[Path], target: Path) -> None:
    items = [
        f'<figure><img src="{html.escape(path.name)}"><figcaption>{html.escape(path.name)}</figcaption></figure>'
        for path in paths
    ]
    target.write_text(GALLERY_HEAD + "\n".join(items), encoding="utf-8")


def paths_command(_args: argparse.Namespace) -> None:
    print("sc2:", find_sc2())
    print("stormex:", find_stormex())
    print("output:", default_out())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Search, filter, extract, preview, and browse SC2 CASC resources.")
    sub = parser.add_subparsers(dest="command", required=True)

    listing = sub.add_parser("list", help="List matching resource paths.")
    listing.add_argument("pattern", nargs="?", default="", help="Substring to search for.")
    listing.add_argument("--regex", help="Regex pattern instead of substring.")
    listing.add_argument("--ext", help="Comma-separated extensions, e.g. dds,tga.")
    listing.add_argument("--limit", type=int, default=0)
    listing.add_argument("--json", action="store_true")
    listing.set_defaults(func=list_command)

    extract = sub.add_parser("extract", help="Extract matching resources.")
    extract.add_argument("pattern")
    extract.add_argument("--out", default=None)
    extract.add_argument("--exact", action="store_true", help="Use only the basename of the path.")
    extract.set_defaults(func=extract_command)

    preview = sub.add_parser("preview", help="Extract and convert images to PNG.")
    preview.add_argument("pattern")
    preview.add_argument("--out", default=None)
    preview.add_argument("--ext", help="Comma-separated source extensions. Default dds,tga.")
    preview.add_argument("--limit", type=int, default=0)
    preview.add_argument("--html", action="store_true", help="Write index.html gallery.")
    preview.set_defaults(func=preview_command)

    paths = sub.add_parser("paths", help="Show detected storage, tool, and output paths.")
    paths.set_defaults(func=paths_command)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
