"""Packs the desk for GitHub Pages, where it runs in the visitor's browser and needs no server.

    python tools/demo.py            writes the page to site/
    python -m http.server -d site   opens it at http://localhost:8000
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tomllib
import zipfile
from importlib.metadata import files
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
LEFT_OUT = {"api.py", "mcp_server.py"}      # the desk doesn't use them, and they need packages it doesn't


def config() -> dict:
    """The app's own look. The page loads the fonts itself."""
    settings = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    settings["theme"].pop("fontFaces")
    return {f"{part}.{name}": value for part in ("browser", "client", "theme") for name, value in settings[part].items()}


def main() -> None:
    shutil.rmtree(SITE, ignore_errors=True)
    shutil.copytree(ROOT / "static", SITE / "static")
    for picture in ("desk.png", "card.png"):
        shutil.copy(ROOT / "docs" / picture, SITE)
    app = [ROOT / "app.py", ROOT / "static" / "logo.svg", *(p for p in (ROOT / "arzquote").glob("*.py") if p.name not in LEFT_OUT),
           *(ROOT / "data").glob("*/*.json"), *(ROOT / "evals" / "results").glob("*/*.json")]
    with zipfile.ZipFile(SITE / "arzquote.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for file in sorted(app):
            out.write(file, file.relative_to(ROOT).as_posix())
        for file in files("rapidfuzz") or []:           # it has no build for the browser, but its plain Python half gives the same answers
            if file.suffix == ".py" and "__pyinstaller" not in file.parts:
                out.write(file.locate(), file.as_posix())
    page = (ROOT / "demo" / "index.html").read_text(encoding="utf-8")
    version = hashlib.sha256(b"".join(p.read_bytes() for p in sorted(app))).hexdigest()[:10]        # so that nobody gets a new page with an old app
    for mark, value in (("/*CONFIG*/{}", json.dumps(config())), ("VERSION", version)):
        assert mark in page
        page = page.replace(mark, value)
    (SITE / "index.html").write_text(page, encoding="utf-8")
    print(f"site/ is ready: {sum(f.stat().st_size for f in SITE.rglob('*') if f.is_file()) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
