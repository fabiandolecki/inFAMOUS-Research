"""Correlate exact native index buffers and vertex signatures at the same RRC command."""
from collections import defaultdict, Counter
import hashlib
import json
from world_census import ROOT
from native_world_editor import read_cell
from infamous_xpp_textures.xpp import parse_xpp
from infamous_xpp_textures.mesh import find_mesh_sections


def main():
    capture = json.loads((ROOT/'reports/v0.3.1/rsx-capture-index.json').read_text())
    payloads_by_hash = defaultdict(list)
    for key, value in capture['payloads'].items():
        payloads_by_hash[value['sha256']].append(int(key))
    commands_by_block = defaultdict(set)
    for command in capture['commands']:
        if command['command'] == 0x41808 and command['argument'] == 0:
            for key in command['memory_refs']:
                commands_by_block[key].add(command['index'])
    blocks_by_payload = defaultdict(list)
    for key, block in capture['memory_blocks'].items():
        blocks_by_payload[block['data_state']].append(int(key))
    proofs = []
    for cell in ['A16', 'A32']:
        _, entry, raw, _ = read_cell(cell)
        parsed = parse_xpp(raw, len(raw))
        for section in find_mesh_sections(raw, parsed):
            start = parsed.data_offset+section.index_offset
            index_bytes = raw[start:start+section.triangle_count*6]
            ids = payloads_by_hash[hashlib.sha256(index_bytes).hexdigest()]
            index_refs = set()
            for key in ids:
                for block_id in blocks_by_payload[key]:
                    index_refs.update(commands_by_block[block_id])
            matched = [m for m in capture['matches'] if m['entry'] == entry and m['record'] == section.record_offset]
            vertex_refs = set(i for m in matched for i in m['replay_command_references'])
            common = sorted(index_refs & vertex_refs)
            if common:
                proofs.append(dict(cell=cell, record_offset=section.record_offset,
                                   native_index_bytes=len(index_bytes), exact_index_payload_ids=ids,
                                   vertex_signature_starts=sorted({m['vertex_start'] for m in matched}),
                                   shared_draw_end_commands=common,
                                   source_position_offset=section.position_offset,
                                   source_index_offset=section.index_offset))
    old = json.loads((ROOT/'staging/v0.3.0/experiments/neon-a32-merged-lift-02/edit.json').read_text())
    edited = {s['record_offset'] for s in old['sections']}
    result = dict(capture_sha256=capture['capture_sha256'], proofs=proofs,
                  source_sections_by_cell=dict(Counter(p['cell'] for p in proofs)),
                  previously_edited_merged_sections_with_same_command_proof=[p['record_offset'] for p in proofs if p['cell']=='A32' and p['record_offset'] in edited],
                  interpretation='Exact full native index payload and substantial native vertex bytes referenced at the same captured draw-end command. Does not establish visible pixels, instance identity, or unique archive ownership of reused geometry.')
    (ROOT/'reports/v0.3.1/native-draw-proofs.json').write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != 'proofs'}, indent=2))


if __name__ == '__main__':
    main()
