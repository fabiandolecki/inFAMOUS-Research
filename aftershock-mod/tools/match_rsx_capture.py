"""Search a real gzip RRC v6 capture for exact, substantial native vertex sequences.

Matches establish byte residency in the serialized capture, not draw ownership.
The RRC payload is not treated as a decoded command stream.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
from world_census import ROOT
from infamous_xpp_textures.psarc import iter_archive_entries
from infamous_xpp_textures.xpp import parse_xpp
from infamous_xpp_textures.mesh import find_mesh_sections


def swapped_words(blob):
    return b''.join(blob[i:i+4][::-1] for i in range(0, len(blob), 4))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--cells', nargs='+', default=['A16', 'A32'])
    parser.add_argument('--all-cells', action='store_true')
    parser.add_argument('--limit-sections', type=int, default=0)
    parser.add_argument('--output', type=Path, default=ROOT/'reports/v0.3.1/capture-matches.json')
    args = parser.parse_args()
    if not 0 <= args.limit_sections <= 10000:
        raise ValueError('Invalid section limit')
    packed = args.capture.read_bytes()
    # Bounded decompression: refuse an oversized capture rather than unbounded allocation.
    with gzip.open(args.capture, 'rb') as stream:
        capture = stream.read(512 * 1024 * 1024 + 1)
    if len(capture) > 512 * 1024 * 1024:
        raise ValueError('Capture exceeds 512 MiB limit')
    if capture[:12] != b'RRC\0\x06\0\0\0\x01\0\0\0':
        raise ValueError('Only observed little-endian RRC v6 captures are accepted')
    census = json.loads((ROOT/'reports/v0.2.0/world-census.json').read_text())['packages']
    wanted = {p['entry']: p for p in census if args.all_cells or p['entry'].strip('/').removesuffix('.xpp') in args.cells}
    by_archive = {}
    for p in wanted.values():
        by_archive.setdefault(p['archive'], set()).add(p['entry'])
    matches = []
    tested = []
    for archive, entries in by_archive.items():
        for entry, raw in iter_archive_entries(archive):
            if entry not in entries:
                continue
            if hashlib.sha256(raw).hexdigest() != wanted[entry]['sha256']:
                raise ValueError('Source differs from retail census')
            parsed = parse_xpp(raw, len(raw))
            sections = find_mesh_sections(raw, parsed)
            sections = sections[:args.limit_sections] if args.limit_sections else sections
            tests = hits = 0
            for section in sections:
                stride = 12 if section.split_streams else 26
                # Native stream bytes retain original stride; no inferred transforms.
                for start in sorted({0, max(0, section.vertex_count//2-3)}):
                    count = min(6, section.vertex_count-start)
                    if count < 4:
                        continue
                    offset = parsed.data_offset + section.position_offset + start*stride
                    payload = raw[offset:offset+count*stride]
                    if len(set(payload)) < 10:
                        continue
                    for mode, pattern in [('native', payload), ('word-swapped', swapped_words(payload))]:
                        tests += 1
                        index = capture.find(pattern)
                        if index >= 0:
                            hits += 1
                            matches.append(dict(entry=entry, record=section.record_offset,
                                                vertex_start=start, bytes=len(pattern), encoding=mode,
                                                capture_offset=index, signature_sha256=hashlib.sha256(pattern).hexdigest()))
            tested.append(dict(entry=entry, sections=len(sections), patterns=tests, hits=hits))
            print(entry, 'patterns', tests, 'hits', hits, flush=True)
    result = dict(capture=str(args.capture), capture_sha256=hashlib.sha256(packed).hexdigest(),
                  capture_uncompressed_bytes=len(capture), rrc_version=6, tested=tested, matches=matches,
                  semantics='Exact bytes in serialized capture; draw ownership and visible building unverified')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))
    print('TOTAL MATCHES', len(matches), flush=True)


if __name__ == '__main__':
    main()
