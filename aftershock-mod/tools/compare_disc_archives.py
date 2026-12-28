"""Read-only streaming comparison of disc archives with installed archives."""
import hashlib
import json
from pathlib import Path
import sys
from world_census import ROOT
sys.path.insert(0, str(ROOT/'vendor/python'))
import pycdlib


class Iso9660View(pycdlib.PyCdlib):
    def _parse_udf_descriptors(self):
        self._has_udf = False

    def _walk_udf_directories(self, extent_to_inode):
        return


def fingerprint(stream):
    digest = hashlib.sha256()
    count = 0
    while block := stream.read(4*1024*1024):
        digest.update(block)
        count += len(block)
    return count, digest.hexdigest()


def main():
    config = json.loads((ROOT/'project.local.json').read_text())
    inventory = json.loads((ROOT/'reports/disc-inventory.json').read_text())
    results = []
    iso = Iso9660View()
    iso.open(config['registered_disc_image'])
    try:
        for slot in (1, 2):
            stem = f'/PS3_GAME/USRDIR/cache/psarc/install{slot}/infamous{slot}.psarc_s;1'
            if not any(f['path'] == stem for f in inventory['files']):
                raise ValueError('Expected archive absent from observed inventory')
            record = iso.get_record(joliet_path=stem)
            with iso.open_file_from_iso(joliet_path=stem) as stream:
                disc_bytes, disc_hash = fingerprint(stream)
            installed = Path(config['installed_game_data'])/f'USRDIR/cache/psarc/install{slot}/infamous{slot}.psarc_s'
            with installed.open('rb') as stream:
                installed_bytes, installed_hash = fingerprint(stream)
            result = dict(disc_entry=stem, disc_extent_byte_offset=record.extent_location()*2048,
                          disc_bytes=disc_bytes, disc_sha256=disc_hash,
                          installed=str(installed), installed_bytes=installed_bytes,
                          installed_sha256=installed_hash, identical=disc_hash == installed_hash)
            results.append(result)
            print(json.dumps(result), flush=True)
    finally:
        iso.close()
    (ROOT/'reports/v0.3.1/disc-installed-archive-comparison.json').write_text(json.dumps(dict(
        iso9660_joliet_view_only=True, archives=results, game_files_modified=False,
        source_precedence_verified=False), indent=2))


if __name__ == '__main__':
    main()
