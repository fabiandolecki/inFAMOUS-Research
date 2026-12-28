"""List an existing disc image and optionally export one file into the workspace."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "vendor/python"))


def main():
    import pycdlib

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", help="Exact path from the disc-inventory report, max 128 MiB")
    parser.add_argument("--iso9660-only", action="store_true", help="Read the ISO9660/Joliet tree without parsing UDF; source image stays read-only")
    args = parser.parse_args()
    config = json.loads((PROJECT / "project.local.json").read_text())
    class Iso9660View(pycdlib.PyCdlib):
        # Some PS3 hybrid images contain a UDF tree this library cannot parse.
        # This opt-in view reads the independent ISO9660/Joliet tree only.
        def _parse_udf_descriptors(self):
            self._has_udf = False

        def _walk_udf_directories(self, extent_to_inode):
            return

    iso = Iso9660View() if args.iso9660_only else pycdlib.PyCdlib()
    iso.open(config["registered_disc_image"])
    try:
        path_key = "udf_path" if iso.has_udf() else "joliet_path" if iso.has_joliet() else "iso_path"
        files = []
        for directory, _, names in iso.walk(**{path_key: "/"}):
            for name in names:
                path = directory.rstrip("/") + "/" + name
                record = iso.get_record(**{path_key: path})
                files.append({"path": path, "bytes": record.data_length})
        report = {"source": config["registered_disc_image"], "path_type": path_key, "udf_skipped": args.iso9660_only, "files": files}
        report_path = PROJECT / "reports/disc-inventory.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n")
        print(f"Disc files: {len(files)}; listing: {report_path}")
        if args.extract:
            match = next((item for item in files if item["path"] == args.extract), None)
            if not match:
                parser.error("File is not in the observed disc inventory")
            if match["bytes"] > 128 * 1024 * 1024:
                parser.error("File exceeds export size limit")
            out_root = PROJECT / "staging/disc-files"
            output = out_root / args.extract.lstrip("/").replace(";1", "")
            if not output.resolve().is_relative_to(out_root.resolve()):
                parser.error("Invalid extraction path")
            output.parent.mkdir(parents=True, exist_ok=True)
            if output.exists():
                parser.error("Destination already exists; preserving original export")
            iso.get_file_from_iso(str(output), **{path_key: args.extract})
            print(f"Exported {output}; sha256 {hashlib.sha256(output.read_bytes()).hexdigest()}")
    finally:
        iso.close()


if __name__ == "__main__":
    main()
