"""Generate Android brand assets; Pillow is only needed while rebuilding resources."""

from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "android" / "app" / "src" / "main" / "res"
MASTER_LOGO = ROOT / "output" / "logo" / "food-cook-logo.png"
CREAM = (255, 248, 241, 255)
PAPER = (255, 253, 249, 255)
LOGO_FALLBACK = (247, 84, 49, 255)


RGBA = Tuple[int, int, int, int]


def master_logo() -> Image.Image:
    """Load the approved transparent logo used by all generated Android assets."""
    if MASTER_LOGO.exists():
        return Image.open(MASTER_LOGO).convert("RGBA")
    # Keep the script self-contained for a clean checkout before the logo is copied.
    image = Image.new("RGBA", (108, 108), (0, 0, 0, 0))
    ImageDraw.Draw(image).ellipse((16, 16, 92, 92), fill=LOGO_FALLBACK)
    return image


def fitted_logo(size: int, max_dimension: float) -> Image.Image:
    """Crop transparent margins and fit the approved mark without distorting it."""
    source = master_logo()
    bbox = source.getchannel("A").getbbox()
    if bbox:
        source = source.crop(bbox)
    scale = min(1.0, max_dimension / max(source.size))
    target_size = (max(1, round(source.width * scale)), max(1, round(source.height * scale)))
    resampling = getattr(Image, "Resampling", Image).LANCZOS
    return source.resize(target_size, resampling)


def composite_centered(image: Image.Image, logo: Image.Image) -> None:
    image.alpha_composite(logo, ((image.width - logo.width) // 2, (image.height - logo.height) // 2))


def rounded_box(draw: ImageDraw.ImageDraw, box: tuple, radius: int, fill: RGBA) -> None:
    """Pillow on the build image is old enough not to expose rounded_rectangle."""
    left, top, right, bottom = box
    radius = max(1, min(radius, (right - left) // 2, (bottom - top) // 2))
    draw.rectangle((left + radius, top, right - radius, bottom), fill=fill)
    draw.rectangle((left, top + radius, right, bottom - radius), fill=fill)
    draw.ellipse((left, top, left + 2 * radius, top + 2 * radius), fill=fill)
    draw.ellipse((right - 2 * radius, top, right, top + 2 * radius), fill=fill)
    draw.ellipse((left, bottom - 2 * radius, left + 2 * radius, bottom), fill=fill)
    draw.ellipse((right - 2 * radius, bottom - 2 * radius, right, bottom), fill=fill)


def launcher(size: int, round_icon: bool = False) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    inset = max(1, round(size * 0.08))
    box = (inset, inset, size - inset - 1, size - inset - 1)
    if round_icon:
        draw.ellipse(box, fill=PAPER)
    else:
        rounded_box(draw, box, max(4, round(size * 0.18)), PAPER)
    composite_centered(image, fitted_logo(size, size * 0.66))
    return image


def splash(width: int, height: int) -> Image.Image:
    image = Image.new("RGBA", (width, height), CREAM)
    diameter = round(min(width, height) * 0.30)
    composite_centered(image, fitted_logo(diameter, diameter))
    return image


def write_png(path: Path, image: Image.Image) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)


def main() -> None:
    density_sizes = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
    for density, size in density_sizes.items():
        write_png(RES / f"mipmap-{density}" / "ic_launcher.png", launcher(size))
        write_png(RES / f"mipmap-{density}" / "ic_launcher_round.png", launcher(size, round_icon=True))
        # The adaptive foreground is oversized by 3x in the generated Capacitor project.
        foreground = Image.new("RGBA", (size * 3, size * 3), (0, 0, 0, 0))
        composite_centered(foreground, fitted_logo(size * 3, size * 3 * 0.58))
        write_png(RES / f"mipmap-{density}" / "ic_launcher_foreground.png", foreground)

    splash_sizes = {
        "drawable": (480, 320),
        "drawable-land-mdpi": (480, 320),
        "drawable-land-hdpi": (800, 480),
        "drawable-land-xhdpi": (1280, 720),
        "drawable-land-xxhdpi": (1600, 960),
        "drawable-land-xxxhdpi": (1920, 1280),
        "drawable-port-mdpi": (320, 480),
        "drawable-port-hdpi": (480, 800),
        "drawable-port-xhdpi": (720, 1280),
        "drawable-port-xxhdpi": (960, 1600),
        "drawable-port-xxxhdpi": (1280, 1920),
    }
    for folder, (width, height) in splash_sizes.items():
        write_png(RES / folder / "splash.png", splash(width, height))


if __name__ == "__main__":
    main()
