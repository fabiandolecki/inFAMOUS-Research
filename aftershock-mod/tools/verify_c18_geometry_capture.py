"""Check original and edited C18 buffers against a single RPCS3 frame capture."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from rsx_capture_index import index_capture
from world_census import ROOT
from infamous_xpp_textures.mesh import find_mesh_sections
from infamous_xpp_textures.xpp import parse_xpp


def streams(path):
    raw = path.read_bytes()
    parsed = parse_xpp(raw, len(raw))
    section = next(s for s in find_mesh_sections(raw, parsed) if s.record_offset == 1494288)
    position = parsed.data_offset + section.position_offset
    index = parsed.data_offset + section.index_offset
    return raw[position:position + section.vertex_count * 12], raw[index:index + section.triangle_count * 6]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    with gzip.open(args.capture, 'rb') as source:
        data = source.read(512 * 1024 * 1024 + 1)
    if len(data) > 512 * 1024 * 1024:
        raise ValueError('Capture exceeds 512 MiB')
    frame = index_capture(data)
    original, indices = streams(ROOT/'staging/v0.3.2/C18/original/C18.xpp')
    edited, edited_indices = streams(ROOT/'staging/v0.3.3/c18-building-2-lower/C18.xpp')
    if indices != edited_indices:
        raise ValueError('Unexpected changes in index data')
    digest = hashlib.sha256(indices).hexdigest()
    matching_index_payloads = {key for key, value in frame['payloads'].items() if value['sha256'] == digest}
    matches = {'original': [], 'edited': []}
    candidates = 0
    for command in frame['commands']:
        if command['command'] != 0x41808 or command['argument'] != 0:
            continue
        ids = {frame['memory_blocks'][key]['data_state'] for key in command['memory_refs']}
        if not ids & matching_index_payloads:
            continue
        candidates += 1
        for kind, vertices in [('original', original), ('edited', edited)]:
            proofs = []
            for key in sorted(ids - matching_index_payloads):
                payload = frame['payloads'][key]
                start = payload['capture_offset']
                end = start + payload['bytes']
                if data.find(vertices, start, end) >= 0:
                    proofs.append(key)
            if proofs:
                matches[kind].append(dict(command=command['index'], position_payloads=proofs,
                                          index_payloads=sorted(ids & matching_index_payloads)))
    result = dict(capture=args.capture.name, full_position_bytes=len(original), full_index_bytes=len(indices),
                  draw_end_commands_with_index=candidates, matches=matches)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
