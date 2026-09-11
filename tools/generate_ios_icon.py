"""Build the iOS icon from the approved master; requires Pillow."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "output/logo/food-cook-logo.png"
TARGET = ROOT / "ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png"


def main():
    with Image.open(SOURCE) as source:
        mark = source.convert("RGBA")
        mark.thumbnail((1024, 1024), getattr(Image, "Resampling", Image).LANCZOS)
        canvas = Image.new("RGBA", (1024, 1024), (255, 253, 249, 255))
        canvas.alpha_composite(mark, ((1024 - mark.width) // 2, (1024 - mark.height) // 2))
        canvas.convert("RGB").save(TARGET, "PNG", optimize=True)
    with Image.open(TARGET) as result:
        result.verify()
    print("iOS AppIcon generated: 1024x1024 RGB, opaque background; master unchanged.")


if __name__ == "__main__":
    main()
