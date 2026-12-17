"""Verify a production build and prepare the static snapshot for Pages on main."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]


def published_pages(sitemap):
    for location in ET.parse(sitemap).findall(".//{*}loc"):
        url = urlsplit(location.text)
        if url.scheme != "https" or url.netloc != "musterteil.de" or not url.path.endswith("/"):
            raise ValueError("Unexpected site URL in sitemap.")
        name = Path(url.path.strip("/")) / "index.html"
        if not (ROOT / name).resolve().is_relative_to(ROOT):
            raise ValueError("Sitemap path escapes the checkout.")
        yield name


def stage(check_only=False, output="dist"):
    build = ROOT / output
    subprocess.run([sys.executable, "-B", "scripts/audit_publication.py", "--enforce"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-B", "scripts/build_magazine.py", "--release", "--output", output], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-B", "scripts/audit_publication.py", "--enforce", "--rendered", output],
                   cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-B", "tests/check_site.py", output, "--release"], cwd=ROOT, check=True)
    current = set(published_pages(ROOT / "sitemap.xml"))
    next_edition = set(published_pages(build / "sitemap.xml"))
    artifacts = {path.relative_to(build) for path in build.rglob("*") if path.is_file()}
    if check_only:
        if current != next_edition:
            raise ValueError("Static snapshot routes are out of sync.")
        for name in artifacts:
            target = ROOT / name
            expected = build / name
            if not target.is_file() or target.read_bytes() != expected.read_bytes():
                # Git's line ending conversion does not change the served text.
                if not target.is_file() or expected.suffix not in {".html", ".css", ".js", ".xml", ".txt"}:
                    raise ValueError(f"Static snapshot is out of sync: {name}")
                if target.read_text(encoding="utf-8") != expected.read_text(encoding="utf-8"):
                    raise ValueError(f"Static snapshot is out of sync: {name}")
        return
    for name in artifacts:
        if not (ROOT / name).resolve().is_relative_to(ROOT):
            raise ValueError(f"Static snapshot path escapes the checkout: {name}")
    for name in sorted(artifacts):
        target = ROOT / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or (build / name).read_bytes() != target.read_bytes():
            shutil.copyfile(build / name, target)
    for name in current - next_edition - artifacts:
        (ROOT / name).unlink(missing_ok=True)
    print(f"Prepared {len(artifacts)} generated files for the Pages publishing branch.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the committed snapshot without copying files.")
    parser.add_argument("--output", default="dist", help="Use an isolated build-directory name supported by build_magazine.py.")
    args = parser.parse_args()
    stage(args.check, args.output)
