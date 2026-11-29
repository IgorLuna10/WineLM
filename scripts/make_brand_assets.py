"""Generate WineLM brand icon and splash assets with scan-corner brackets framing a wine glass."""

import sys
from pathlib import Path
from PIL import Image, ImageDraw

BURGUNDY = (136, 19, 55)  # #881337
WHITE = (255, 255, 255)
OUT = Path("mobile/assets")
OUT.mkdir(parents=True, exist_ok=True)


def draw_mark(size: int, scale: float = 1.0) -> Image.Image:
    """Draw scan-corner brackets framing a minimal wine glass silhouette on a burgundy RGB canvas."""
    img = Image.new("RGB", (size, size), BURGUNDY)  # RGB: no alpha, required by App Store
    d = ImageDraw.Draw(img)

    cx, cy = size // 2, size // 2
    box_size = int(size * 0.58 * scale)
    x0 = cx - box_size // 2
    y0 = cy - box_size // 2
    x1 = x0 + box_size
    y1 = y0 + box_size

    arm = int(box_size * 0.22)
    sw = max(4, int(box_size * 0.052))
    r = int(box_size * 0.065)

    # Top-left scan bracket
    d.line([(x0 + r, y0), (x0 + arm, y0)], fill=WHITE, width=sw)
    d.line([(x0, y0 + r), (x0, y0 + arm)], fill=WHITE, width=sw)
    d.arc([x0, y0, x0 + 2 * r, y0 + 2 * r], 180, 270, fill=WHITE, width=sw)

    # Top-right scan bracket
    d.line([(x1 - arm, y0), (x1 - r, y0)], fill=WHITE, width=sw)
    d.line([(x1, y0 + r), (x1, y0 + arm)], fill=WHITE, width=sw)
    d.arc([x1 - 2 * r, y0, x1, y0 + 2 * r], 270, 360, fill=WHITE, width=sw)

    # Bottom-left scan bracket
    d.line([(x0 + r, y1), (x0 + arm, y1)], fill=WHITE, width=sw)
    d.line([(x0, y1 - arm), (x0, y1 - r)], fill=WHITE, width=sw)
    d.arc([x0, y1 - 2 * r, x0 + 2 * r, y1], 90, 180, fill=WHITE, width=sw)

    # Bottom-right scan bracket
    d.line([(x1 - arm, y1), (x1 - r, y1)], fill=WHITE, width=sw)
    d.line([(x1, y1 - arm), (x1, y1 - r)], fill=WHITE, width=sw)
    d.arc([x1 - 2 * r, y1 - 2 * r, x1, y1], 0, 90, fill=WHITE, width=sw)

    # Wine glass silhouette
    glass_h = int(box_size * 0.52)
    bowl_w = int(box_size * 0.16)
    bowl_top = cy - int(glass_h * 0.48)
    bowl_h = int(glass_h * 0.44)

    # Bowl
    d.pieslice([cx - bowl_w, bowl_top - bowl_h, cx + bowl_w, bowl_top + bowl_h], 0, 180, fill=WHITE)

    # Stem
    stem_w = max(3, int(box_size * 0.024))
    stem_bottom = bowl_top + glass_h - int(glass_h * 0.06)
    d.rectangle([cx - stem_w, bowl_top + bowl_h - 2, cx + stem_w, stem_bottom], fill=WHITE)

    # Base
    base_w = int(bowl_w * 0.88)
    base_h = max(6, int(glass_h * 0.055))
    d.rounded_rectangle([cx - base_w, stem_bottom, cx + base_w, stem_bottom + base_h], radius=base_h // 2, fill=WHITE)

    return img


if __name__ == "__main__":
    replace = "--replace" in sys.argv
    icon_filename = "icon-only.png" if replace else "icon-preview.png"
    splash_filename = "splash.png" if replace else "splash-preview.png"

    icon_img = draw_mark(1024, 1.0)
    icon_img.save(OUT / icon_filename)

    splash_img = draw_mark(2732, 0.8)
    splash_img.save(OUT / splash_filename)

    if replace:
        print(f"Replaced existing assets: {OUT / icon_filename} and {OUT / splash_filename}")
    else:
        print(f"Generated preview assets: {OUT / icon_filename} and {OUT / splash_filename}")
        print("Run with --replace to overwrite production icon-only.png and splash.png.")
