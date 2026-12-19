"""Serialize an approved snapshot push and verify that Pages serves it."""

import argparse
import json
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from audit_publication import publication_report, enforce
from localized_editions import DOMAIN, PUBLIC_EDITIONS, edition_path


ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(("git", *args), cwd=ROOT, text=True).strip()


@contextmanager
def deployment_lock(path):
    with path.open("a+b") as lock:
        if sys.platform == "win32":
            import msvcrt

            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise ValueError("A magazine deployment is already running") from exc
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise ValueError("A magazine deployment is already running") from exc
            try:
                yield
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def live_matches(route):
    target = ROOT / route.strip("/")
    local = target / "index.html" if route.endswith("/") else target
    request = Request(DOMAIN + route, headers={"Cache-Control": "no-cache", "User-Agent": "musterteil.de release verification"})
    try:
        with urlopen(request, timeout=8) as response:
            deployed = response.read().decode("utf-8").replace("\r\n", "\n")
            return not response.headers.get("Set-Cookie") and deployed == local.read_text(encoding="utf-8")
    except (TimeoutError, URLError):
        return False


def publish(slugs, timeout):
    common = ROOT / git("rev-parse", "--git-common-dir")
    with deployment_lock(common / "musterteil-pages.lock"):
        if git("status", "--porcelain"):
            raise ValueError("Commit the tested public snapshot before publication")
        rows = json.loads((ROOT / "content/articles.json").read_text(encoding="utf-8"))
        enforce(publication_report(ROOT, rows))
        catalogue = {item["slug"] for item in rows if item.get("published_at")}
        if set(slugs) - catalogue:
            raise ValueError("Cannot verify an article outside the reviewed public catalogue")
        check_output = datetime.now().strftime("dist-preview-%Y-%m-%d-%H%M%S")
        subprocess.run([sys.executable, "-B", "scripts/stage_site.py", "--check", "--output", check_output],
                       cwd=ROOT, check=True)
        git("fetch", "origin", "refs/heads/main:refs/remotes/origin/main")
        git("merge-base", "--is-ancestor", "origin/main", "HEAD")
        commit = git("rev-parse", "HEAD")
        git("push", "origin", "HEAD:refs/heads/main")
        print(f"Pushed {commit}. Waiting for GitHub Pages.", flush=True)
        routes = ["/", "/sitemap.xml", "/en/privacy/"]
        routes.extend(edition_path(code, f"articles/{slug}") for slug in slugs for code in PUBLIC_EDITIONS)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if all(live_matches(route) for route in routes):
                print(f"Verified {commit} over HTTPS on {len(routes)} routes. Run the separate live browser check.")
                return
            time.sleep(8)
        raise ValueError(f"GitHub accepted {commit}, but the live snapshot did not match before the timeout")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--article", action="append", default=[], help="Verify each language of this changed article after pushing.")
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()
    try:
        publish(args.article, args.timeout)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
