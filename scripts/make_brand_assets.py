from pathlib import Path
from PIL import Image, ImageDraw

BURGUNDY = (136, 19, 55)
WHITE = (255, 255, 255)
OUT = Path("mobile/assets")
OUT.mkdir(parents=True, exist_ok=True)


def glass(size: int, scale: float) -> Image.Image:
    """Draw a simple wine glass centered on a burgundy RGB canvas."""
    img = Image.new("RGB", (size, size), BURGUNDY)  # RGB: no alpha, as App Store requires
    d = ImageDraw.Draw(img)
    cx = size // 2
    top = int(size * 0.28)
    bowl_h = int(size * 0.30 * scale)
    bowl_w = int(size * 0.30 * scale)
    stem_w = max(8, int(size * 0.025))
    base_w = int(size * 0.20 * scale)

    d.ellipse([cx - bowl_w, top, cx + bowl_w, top + bowl_h * 2], fill=WHITE)
    d.rectangle([cx - stem_w, top + bowl_h * 2 - 10, cx + stem_w, top + bowl_h * 2 + int(size * 0.18)], fill=WHITE)
    base_y = top + bowl_h * 2 + int(size * 0.18)
    d.rounded_rectangle([cx - base_w, base_y, cx + base_w, base_y + stem_w * 2], radius=stem_w, fill=WHITE)
    return img


if __name__ == "__main__":
    glass(1024, 1.0).save(OUT / "icon-only.png")
    glass(2732, 0.8).save(OUT / "splash.png")
    print("Wrote", OUT / "icon-only.png", "and", OUT / "splash.png")
