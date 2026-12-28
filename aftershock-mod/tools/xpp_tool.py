"""Run the pinned local asset toolkit without a global installation."""

from pathlib import Path
import sys

VENDOR_SOURCE = Path(__file__).resolve().parents[1] / "vendor/infamous-xpp-textures/src"
if not VENDOR_SOURCE.is_dir():
    raise SystemExit("Missing vendor/infamous-xpp-textures checkout. See README.md.")
sys.path.insert(0, str(VENDOR_SOURCE))

if __name__ == "__main__":
    from infamous_xpp_textures.cli import main

    raise SystemExit(main(sys.argv[1:] or ["--help"]))
