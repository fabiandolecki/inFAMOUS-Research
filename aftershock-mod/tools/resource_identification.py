"""Read-only resource catalog and raw mesh extraction. No engine placement claims."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import struct
from world_census import ROOT
from infamous_xpp_textures.psarc import read_toc, extract_entry
from infamous_xpp_textures.xpp import parse_xpp
from infamous_xpp_textures.mesh import find_mesh_sections


def raw_mesh(data, parsed, section):
    stride = 12 if section.split_streams else 26
    positions = [struct.unpack_from('>3f', data, parsed.data_offset + section.position_offset + i * stride)
                 for i in range(section.vertex_count)]
    indices = struct.unpack_from(f'>{section.triangle_count * 3}H', data,
                                 parsed.data_offset + section.index_offset)
    if max(indices) >= len(positions):
        raise ValueError('Index leaves position stream')
    return positions, indices


def path_hash(name):
    return hashlib.md5(name.upper().encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cells', nargs='+', default=['A16', 'A32'])
    args = parser.parse_args()
    from native_world_editor import source_for
    for cell in args.cells:
        source_for(cell)  # strict known-cell/path validation before writes
    out = ROOT / 'exports/v0.3.1/resource-browser'
    out.mkdir(parents=True, exist_ok=True)
    report = ROOT / 'reports/v0.3.1'
    report.mkdir(parents=True, exist_ok=True)
    census = json.loads((ROOT / 'reports/v0.2.0/world-census.json').read_text())
    inventory = json.loads((ROOT / 'reports/game-inventory.json').read_text())
    name_refs = defaultdict(list)
    archives = []
    for archive in inventory['archives']:
        info, entries, names, blocks = read_toc(archive['path'])
        records = []
        for name, entry in zip(names, entries[1:], strict=True):
            record = dict(name=name, stored_md5=entry['md5'], uppercase_path_md5=path_hash(name),
                          hash_matches=entry['md5'] == path_hash(name), offset=entry['offset'],
                          decompressed_bytes=entry['length'], first_block=entry['zindex'])
            records.append(record)
            name_refs[name].append(archive['path'])
        archives.append(dict(path=archive['path'], header=info, entries=records))
    catalog = []
    for package in census['packages']:
        wrappers = sorted(package['identity_wrappers'], key=lambda w: w['offset'])
        for section in package['static_sections']:
            prior = [w for w in wrappers if w['offset'] <= section['record_offset']]
            owner = prior[-1]['name'] if prior else '(unresolved)'
            catalog.append(dict(cell=package['entry'].strip('/').removesuffix('.xpp'),
                                archive=package['archive'], entry=package['entry'],
                                resource_candidate=owner, owner_method='nearest preceding wrapper; heuristic',
                                **section))
    raw_cells = {}
    proof_file = report / 'native-draw-proofs.json'
    proofs = json.loads(proof_file.read_text())['proofs'] if proof_file.exists() else []
    proof_lookup = {(p['cell'], p['record_offset']): p for p in proofs}
    for row in catalog:
        proof = proof_lookup.get((row['cell'], row['record_offset']))
        row['captured_draw_commands'] = proof['shared_draw_end_commands'] if proof else []
    duplicates = defaultdict(list)
    for cell in args.cells:
        archive, entry = source_for(cell)
        raw = extract_entry(archive, entry)
        expected = next(p['sha256'] for p in census['packages'] if p['entry'] == entry)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('Installed source differs from protected retail census')
        parsed = parse_xpp(raw, len(raw))
        by_offset = {s['record_offset']: s for s in catalog if s['cell'] == cell}
        meshes = []
        for section in find_mesh_sections(raw, parsed):
            positions, indices = raw_mesh(raw, parsed, section)
            position_bytes = b''.join(struct.pack('>3f', *p) for p in positions)
            index_bytes = struct.pack(f'>{len(indices)}H', *indices)
            stream_hash = hashlib.sha256(position_bytes + index_bytes).hexdigest()
            metadata = by_offset[section.record_offset]
            meshes.append(dict(record=section.record_offset, resource=metadata['resource_candidate'],
                               name=metadata['name'], positions=positions, indices=indices,
                               bounds=section.bounds, stream_sha256=stream_hash))
            duplicates[stream_hash].append(dict(cell=cell, record=section.record_offset))
        raw_cells[cell] = dict(source_sha256=expected, data_offset=parsed.data_offset,
                               coordinate_mode='raw native XYZ; no joint or scene transforms applied', meshes=meshes)
        print(cell, len(meshes), 'raw sections', flush=True)
    summary = dict(schema='aftershock-resource-identification-v1', game_files_modified=False,
                   archive_index=archives, duplicate_entry_names={n: p for n, p in name_refs.items() if len(p) > 1},
                   raw_stream_duplicates={h: v for h, v in duplicates.items() if len(v) > 1},
                   raw_cells=list(raw_cells), catalog_sections=len(catalog),
                   runtime_resource_binding_verified=False)
    (report / 'archive-resource-index.json').write_text(json.dumps(summary, indent=2))
    (out / 'raw-cells.json').write_text(json.dumps(raw_cells, separators=(',', ':')))
    # Script embedding permits local file use without a server or network dependency.
    (out / 'catalog.js').write_text('window.CATALOG=' + json.dumps(catalog).replace('<', '\\u003c') +
                                   ';window.RAW=' + json.dumps(raw_cells).replace('<', '\\u003c') + ';')
    template = (ROOT / 'tools/resource_browser.html').read_text(encoding='utf-8')
    (out / 'index.html').write_text(template, encoding='utf-8')
    print(json.dumps({'catalog_sections': len(catalog), 'output': str(out),
                      'hash_matches': sum(r['hash_matches'] for a in archives for r in a['entries']),
                      'hash_tests': sum(len(a['entries']) for a in archives),
                      'duplicate_names': len(summary['duplicate_entry_names']),
                      'exact_stream_duplicate_groups': len(summary['raw_stream_duplicates'])}, indent=2))


if __name__ == '__main__':
    main()
