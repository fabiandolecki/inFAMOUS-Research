"""Project exact C18 mesh matches in one existing RSX capture."""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import struct

from inspect_rsx_transforms import as_float, bounds, draw_states, position_matrix, project, state_summary
from rsx_capture_index import index_capture
from infamous_xpp_textures.mesh import find_mesh_sections
from infamous_xpp_textures.xpp import parse_xpp


def match_meshes(data, capture, raw):
    xpp = parse_xpp(raw, len(raw))
    by_index_hash = defaultdict(list)
    for section in find_mesh_sections(raw, xpp):
        index_start = xpp.data_offset + section.index_offset
        indices = raw[index_start:index_start + section.triangle_count*6]
        by_index_hash[hashlib.sha256(indices).hexdigest()].append((section, indices))
    matches = {}
    position_address = None
    for command in capture['commands']:
        if command['command'] == 0x41680:
            position_address = command['argument'] & 0x7fffffff
        if command['command'] != 0x41808 or command['argument']:
            continue
        blocks = [capture['memory_blocks'][key] for key in command['memory_refs']]
        for block in blocks:
            digest = capture['payloads'][block['data_state']]['sha256']
            for section, indices in by_index_hash.get(digest, ()):
                stride = 12 if section.split_streams else 26
                position_start = xpp.data_offset + section.position_offset
                if not indices:
                    continue
                last_vertex = max(index for (index,) in struct.iter_unpack('>H', indices))
                if last_vertex >= section.vertex_count:
                    continue
                length = last_vertex*stride + 12
                positions = raw[position_start:position_start+length]
                for position_block in blocks:
                    payload = capture['payloads'][position_block['data_state']]
                    delta = position_address - position_block['offset'] if position_address is not None else -1
                    start = payload['capture_offset'] + delta
                    if 0 <= delta <= payload['bytes'] - length and data.startswith(positions, start):
                        reference = section, positions, indices, stride, position_address
                        matches.setdefault(command['index'], []).append(reference)
                        break
    return matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('xpp', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--records', type=int, nargs='+', default=[1494288, 1510800])
    args = parser.parse_args()
    with gzip.open(args.capture, 'rb') as source:
        data = source.read(512*1024*1024+1)
    if len(data) > 512*1024*1024:
        raise ValueError('Capture exceeds 512 MiB')
    frame = index_capture(data)
    matches = match_meshes(data, frame, args.xpp.read_bytes())
    states = draw_states(frame, matches)
    draws = []
    for command, references in matches.items():
        state = states[command]
        registers = state[0]
        matrix = position_matrix(state)
        fields = state_summary(registers)
        for section, positions, indices, stride, address in references:
            if section.record_offset not in args.records:
                continue
            if registers.get(0x1680, 0)&0x7fffffff != address or registers.get(0x1740, 0)&0xffff != stride*256+0x32:
                continue
            polygons = None
            if matrix:
                point_list = [struct.unpack_from('>3f', positions, offset)
                              for offset in range(0, len(positions), stride)]
                faces = [face for face in struct.iter_unpack('>3H', indices) if len(set(face)) == 3]
                if faces and max(max(face) for face in faces) < len(point_list):
                    polygons = project(point_list, faces, matrix[1], registers)
            draws.append(dict(command=command, record=section.record_offset, vertices=section.vertex_count,
                              triangles=section.triangle_count, state=fields,
                              matched_position_byte_span=len(positions), matched_index_bytes=len(indices),
                              scissor=[(registers[k] & 0xffff, registers[k] >> 16) for k in (0x8c0, 0x8c4)],
                              viewport_offset_xy=[as_float(registers[k]) for k in (0xa20, 0xa24)],
                              viewport_scale_xy=[as_float(registers[k]) for k in (0xa30, 0xa34)],
                              cull_enable=registers.get(0x183c),
                              cull_face=registers.get(0x1830), front_face=registers.get(0x1834),
                              constant_slots=matrix[0] if matrix else None,
                              local_to_clip_columns=matrix[1] if matrix else None,
                              unoccluded_frustum_bounds=bounds(polygons) if polygons else None,
                              projected_triangle_count=len(polygons) if polygons is not None else None,
                              projected_polygons=polygons if fields['targets'] else None))
    args.output.write_text(json.dumps(dict(capture=args.capture.name, draws=draws))+'\n')
    for draw in draws:
        if draw['record'] in (1494288, 1510800):
            print(draw['command'], draw['record'], draw['triangles'], draw['state']['targets'],
                  draw['constant_slots'], draw['unoccluded_frustum_bounds'])


if __name__ == '__main__':
    main()
