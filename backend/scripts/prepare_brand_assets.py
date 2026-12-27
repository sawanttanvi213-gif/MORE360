"""Build the web versions of the supplied artwork. Originals in frontend/public/assets are only read.

Run from the backend folder: python -m scripts.prepare_brand_assets
Output: frontend/public/assets/web, frontend/app/icon.png, frontend/app/apple-icon.png, backend/app/assets/more-logo.png
"""

from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "frontend/public/assets"
WEB = SOURCE / "web"
DRAWN_ON = (234, 243, 250)  # The background color the artwork is drawn on.

# Empty margin removed around each picture, as fractions of width and height. Every platform stays complete.
DEPARTMENTS = ["real-estate", "youth", "community", "marketing", "green-energy", "digital", "administration"]
CROPS = {"login-hero": (0, 0.14, 1, 0.88), "executive-overview": (0.585, 0.05, 1, 0.95), "scenario-planner": (0, 0.05, 1, 0.97)}


def logo() -> Image.Image:
    """Turn the opaque white background transparent. Colors and proportions are unchanged."""
    im = Image.open(SOURCE / "brand/more-logo.png").convert("RGBA")
    flat = Image.new("RGBA", im.size, "white")
    flat.alpha_composite(im)
    px = flat.load()
    for y in range(flat.height):
        for x in range(flat.width):
            r, g, b, _ = px[x, y]
            # Distance from white is the coverage of the ink. A soft step keeps the anti-aliased edge without a halo.
            a = min(255, max(0, (255 - min(r, g, b) - 8) * 2))
            if a and a < 255:
                f = a / 255
                r, g, b = (max(0, min(255, round((c - 255 * (1 - f)) / f))) for c in (r, g, b))
            px[x, y] = (r, g, b, a) if a else (255, 255, 255, 0)
    return flat.crop(flat.getchannel("A").getbbox())


def insights() -> Image.Image:
    im = Image.open(SOURCE / "brand/more-insights-icon.png").convert("RGBA")
    im.putalpha(im.getchannel("A").point(lambda a: 0 if a < 20 else a))  # Stray near-invisible pixels.
    im = im.crop(im.getchannel("A").getbbox())
    return padded(im, 1.0)


def padded(im: Image.Image, scale: float, background=(0, 0, 0, 0)) -> Image.Image:
    side = round(max(im.size) / scale)
    out = Image.new("RGBA", (side, side), background)
    out.alpha_composite(im, ((side - im.width) // 2, (side - im.height) // 2))
    return out


def scene(path: Path, crop: tuple[float, float, float, float]) -> Image.Image:
    """Trim empty margin and make the flat background transparent, so the picture has no visible border on ice blue."""
    im = Image.open(path).convert("RGB")
    im = im.crop(tuple(round(v * s) for v, s in zip(crop, im.size * 2, strict=True)))
    r, g, b = ImageChops.difference(im, Image.new("RGB", im.size, DRAWN_ON)).split()
    distance = ImageChops.lighter(ImageChops.lighter(r, g), b).filter(ImageFilter.GaussianBlur(1.5))
    # Soft shadows fade out gradually. White floors and walls differ enough from the background to stay solid.
    im.putalpha(distance.point(lambda d: 0 if d <= 5 else 255 if d >= 14 else round((d - 5) / 9 * 255)))
    return im


def main() -> None:
    WEB.mkdir(exist_ok=True)
    mark = logo()
    mark.save(WEB / "more-logo.png", optimize=True)
    target = ROOT / "backend/app/assets"
    target.mkdir(exist_ok=True)
    mark.save(target / "more-logo.png", optimize=True)
    padded(mark, 0.94).resize((96, 96), Image.LANCZOS).save(ROOT / "frontend/app/icon.png", optimize=True)
    padded(mark, 0.72, (255, 255, 255, 255)).convert("RGB").resize((180, 180), Image.LANCZOS).save(ROOT / "frontend/app/apple-icon.png", optimize=True)
    insights().resize((256, 256), Image.LANCZOS).save(WEB / "more-insights-icon.png", optimize=True)
    for name in DEPARTMENTS:
        scene(SOURCE / f"departments/{name}.png", (0, 0.125, 1, 0.875)).save(WEB / f"{name}.webp", quality=90, method=6)
    for name, crop in CROPS.items():
        scene(SOURCE / f"illustrations/{name}.png", crop).save(WEB / f"{name}.webp", quality=90, method=6)
    for f in sorted(WEB.iterdir()):
        print(f"{f.name:28} {Image.open(f).size} {f.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
