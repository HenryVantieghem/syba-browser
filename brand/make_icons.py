# /// script
# dependencies = ["pillow", "resvg_py"]
# ///
"""Render every SYBA Browser icon into brand/icons/. Run on a Mac with Xcode: uv run brand/make_icons.py

The plate, light, size and shadow are those of Ardia's icon; the mark is SYBA's word. Apple's ictool draws the glass.
"""
import base64
import io
import json
import pathlib
import re
import subprocess
import tempfile

import resvg_py
from PIL import Image, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "icons"
WORDMARK = re.search(r' d="([^"]+)"', (HERE / "syba-wordmark.svg").read_text()).group(1)
LEFT, RIGHT, TOP, BOTTOM = 39.0, 2254.0, -710.0, 150.0
SQUIRCLE = (
    "M 395.4 0 L 628.6 0 C 695.1 0 769.5 0 821.3 10.6 C 916.4 28.3 995.7 107.6 1013.4 202.7 "
    "C 1024 254.5 1024 328.9 1024 395.4 L 1024 628.6 C 1024 695.1 1024 769.5 1013.4 821.3 "
    "C 995.7 916.4 916.4 995.7 821.3 1013.4 C 769.5 1024 695.1 1024 628.6 1024 L 395.4 1024 "
    "C 328.9 1024 254.5 1024 202.7 1013.4 C 107.6 995.7 28.3 916.4 10.6 821.3 C 0 769.5 0 695.1 0 628.6 "
    "L 0 395.4 C 0 328.9 0 254.5 10.6 202.7 C 28.3 107.6 107.6 28.3 202.7 10.6 C 254.5 0 328.9 0 395.4 0 Z"
)
ICTOOL = "/Applications/Xcode.app/Contents/Applications/Icon Composer.app/Contents/Executables/ictool"
WORD = 800
BODY = 824  # of 1024: the plate of a Mac icon, the rest is room for its shadow
LOOKS = {
    "default": ("#C5D9EA", "#9BB9D2", "#0063E6"),
    "dark": ("#142233", "#07101A", "#2E93FF"),
    "daylight": ("#FFFFFF", "#ECEEF2", "#007BFF"),
    "midnight": ("#1B2B47", "#080D18", "#8FC2FF"),
    "mono": ("#D5D8DE", "#A9AFB9", "#23272E"),
    "noir": ("#26272A", "#070708", "#F4F5F7"),
    "ocean": ("#8CCBEE", "#2C5FB4", "#FFFFFF"),
    "plum": ("#E7BCD6", "#8D5583", "#FFFFFF"),
}


def wordmark_path(width, center_y=512.0):
    scale = width / (RIGHT - LEFT)
    dx = 512.0 - scale * (LEFT + RIGHT) / 2
    dy = center_y - scale * (TOP + BOTTOM) / 2
    out = []
    for command, body in re.findall(r"([A-Za-z])([^A-Za-z]*)", WORDMARK):
        if command not in "MLCHVZ":
            raise SystemExit(f"make_icons: the wordmark uses {command}")
        numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", body)]
        if command == "H":
            moved = [n * scale + dx for n in numbers]
        elif command == "V":
            moved = [n * scale + dy for n in numbers]
        else:
            moved = [n * scale + (dy if i % 2 else dx) for i, n in enumerate(numbers)]
        out.append(command + " ".join(f"{n:.3f}" for n in moved))
    return "".join(out)


def tile(look):
    top, bottom, ink = LOOKS[look]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">'
        f'<defs><linearGradient id="p" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{top}"/>'
        f'<stop offset="1" stop-color="{bottom}"/></linearGradient></defs>'
        f'<path d="{SQUIRCLE}" fill="url(#p)"/><path d="{wordmark_path(WORD)}" fill="{ink}"/></svg>'
    )


def stencil():
    """The New Tab mark. Ardia fills its shape with the theme's color, so the word is cut out of the tile."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><defs><mask id="word">'
        f'<rect width="1024" height="1024" fill="#fff"/><path d="{wordmark_path(860)}" fill="#000"/></mask></defs>'
        f'<path mask="url(#word)" d="{SQUIRCLE}"/></svg>'
    )


def png(svg, size):
    data = bytes(resvg_py.svg_to_bytes(svg_string=svg, width=1024, height=1024))
    return Image.open(io.BytesIO(data)).convert("RGBA").resize((size, size), Image.LANCZOS)


def save(image, rel):
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)


def layered(folder, looks):
    """An Icon Composer document: the word as one sheet of glass on the plate, lit like Ardia's front ridge."""
    assets = folder / "Assets"
    assets.mkdir(parents=True, exist_ok=True)

    def srgb(value):
        return "srgb:" + ",".join(f"{int(value[i:i + 2], 16) / 255:.5f}" for i in (1, 3, 5)) + ",1.00000"

    fills, images = [], []
    for appearance, (top, bottom, ink) in looks.items():
        only = {} if appearance == "light" else {"appearance": appearance}
        (assets / f"syba-{appearance}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">'
            f'<path d="{wordmark_path(WORD)}" fill="{ink}"/></svg>\n'
        )
        images.append({**only, "value": f"syba-{appearance}.svg"})
        fills.append({**only, "value": {
            "linear-gradient": [srgb(top), srgb(bottom)],
            "orientation": {"start": {"x": 0.5, "y": 0}, "stop": {"x": 0.5, "y": 1}},
        }})
    icon = {
        "groups": [{
            "name": "syba",
            "lighting": "individual",
            "blur-material": 0.42,
            "layers": [{"name": "syba", "glass": True, "image-name-specializations": images}],
            "shadow": {"kind": "layer-color", "opacity": 0.46},
            "specular": True,
            "translucency": {"enabled": False, "value": 0.5},
        }],
        "supported-platforms": {"squares": ["macOS"]},
        "fill-specializations": fills,
    }
    (folder / "icon.json").write_text(json.dumps(icon, indent=2) + "\n")


def glass(look):
    """The full-size plate as macOS draws it."""
    with tempfile.TemporaryDirectory() as work:
        document, picture = pathlib.Path(work) / "syba.icon", pathlib.Path(work) / "syba.png"
        layered(document, {"light": LOOKS[look]})
        subprocess.run([ICTOOL, document, "--export-image", "--output-file", picture, "--platform", "macOS", "--rendition",
                        "Default", "--width", "1024", "--height", "1024", "--scale", "1", "--design-generation", "27"],
                       check=True, stdout=subprocess.DEVNULL)
        return Image.open(picture).convert("RGBA")


def full_square(look, plate=None):
    """An iPhone icon: the plate runs to the edges, because iOS cuts the corners itself."""
    top, bottom, ink = LOOKS[look]
    word = "" if plate else f'<path d="{wordmark_path(WORD)}" fill="{ink}"/>'
    square = png(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><defs><linearGradient id="p" x1="0" y1="0" x2="0" y2="1">'
        f'<stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient></defs>'
        f'<rect width="1024" height="1024" fill="url(#p)"/>{word}</svg>', 1024)
    if plate:
        square.alpha_composite(plate)
    return square.convert("RGB")


def on_desktop(plate):
    """The plate at a Mac icon's size, on its soft shadow."""
    edge = (1024 - BODY) // 2
    body = plate.resize((BODY, BODY), Image.LANCZOS)
    shade = Image.new("L", (1024, 1024))
    shade.paste(body.getchannel("A").point(lambda a: a * 3 // 10), (edge, edge + 8))
    out = Image.new("RGBA", (1024, 1024))
    out.putalpha(shade.filter(ImageFilter.GaussianBlur(13)))
    out.alpha_composite(body, (edge, edge))
    return out


# The word is unreadable at the 16 points of a toolbar button, so the button is a shield in SYBA blue.
SHIELD = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">'
    '<path d="M32 4 56 12.5V30c0 14.6-9.6 25-24 30C17.600 55 8 44.600 8 30V12.500Z" fill="#007BFF"/>'
    '<path d="m21 32 8 8 15-16" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


def main():
    default = glass("default")
    mac = on_desktop(default)
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            save(mac.resize((size * scale, size * scale), Image.LANCZOS), f"appiconset/icon_{size}x{size}_{scale}x.png")
    for look in LOOKS:
        if look == "dark":
            continue
        save(png(tile(look), 512), f"app-icons/{look}-flat.png")
        save(full_square(look), f"phone/{look}-flat.png")
        save(full_square(look, glass(look)), f"phone/{look}.png")
        if look != "default":
            save(on_desktop(glass(look)).resize((512, 512), Image.LANCZOS), f"app-icons/{look}.png")
    save(default.resize((512, 512), Image.LANCZOS), "app-icon.png")
    save(png(stencil(), 32), "new-tab-mark.png")
    layered(OUT / "AppIcon.icon", {
        "light": LOOKS["default"], "dark": LOOKS["dark"], "tinted": ("#8E96A0", "#68717C", "#FFFFFF"),
    })
    layered(OUT / "AppIcon-Dev.icon", {
        "light": ("#0B1220", "#05080F", "#FF9F0A"), "dark": ("#0B1220", "#05080F", "#FF9F0A"),
        "tinted": ("#3A3F47", "#1C1F24", "#FFFFFF"),
    })
    default.resize((256, 256), Image.LANCZOS).save(
        OUT / "SYBA.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]
    )
    buffer = io.BytesIO()
    png(SHIELD, 64).save(buffer, "PNG", optimize=True)
    (OUT / "syba_shield_icon.b64").write_text(base64.b64encode(buffer.getvalue()).decode())
    (OUT / "syba-mark.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="102 102 820 820" width="820" height="820">'
        f'<path d="{wordmark_path(800)}" fill="#007BFF"/></svg>\n'
    )
    (OUT / "front-path.txt").write_text(wordmark_path(820) + "\n")
    print(f"wrote {sum(1 for p in OUT.rglob('*') if p.is_file())} files to {OUT}")


main()
