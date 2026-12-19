"""Create smaller delivery copies of large approved images (needs Pillow; run before a build).

The approved original stays untouched and linked. `content/image_previews.json` binds every copy
to the SHA-256 of its original, so a replaced original invalidates its previews.
"""

import hashlib
import json
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
THRESHOLD = 150_000
SIZES = {"card": (800, "webp", {"quality": 82, "method": 6}),
         "full": (1600, "jpg", {"quality": 84, "progressive": True, "optimize": True})}


def flatten(image):
    image = image.convert("RGBA")
    page = Image.new("RGBA", image.size, "white")
    page.alpha_composite(image)
    return page.convert("RGB")


def main():
    target = ROOT / "assets/media/preview"
    target.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for original in sorted((ROOT / "assets/media").iterdir()):
        if not original.is_file() or original.stat().st_size < THRESHOLD:
            continue
        entry = {"sha256": hashlib.sha256(original.read_bytes()).hexdigest()}
        with Image.open(original) as source:
            picture = flatten(source)
        for name, (edge, suffix, options) in SIZES.items():
            copy = picture.copy()
            copy.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            path = target / f"{original.stem}-{name}.{suffix}"
            copy.save(path, **options)
            if path.stat().st_size < original.stat().st_size:
                entry[name] = path.relative_to(ROOT).as_posix()
            else:
                path.unlink()
        manifest[original.relative_to(ROOT).as_posix()] = entry
    (ROOT / "content/image_previews.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared previews for {len(manifest)} originals.")


if __name__ == "__main__":
    main()
