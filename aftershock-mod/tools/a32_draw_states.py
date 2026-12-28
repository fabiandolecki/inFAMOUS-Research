"""Inspect observed RSX render-state writes for the sixteen matched A32 sections.

Register offsets are from the installed revision's gcm_enums.h. Color/depth
observations are reported separately from unproven final pixel visibility.
"""
from collections import Counter
import json
from world_census import ROOT

FIELDS = {0x200:'clip_x',0x204:'clip_y',0x208:'surface_format',0x210:'color_a',
          0x214:'depth',0x218:'color_b',0x220:'targets',0x288:'color_c',0x28c:'color_d',
          0x324:'color_mask',0x370:'color_mask_mrt',0x8e4:'shader',
          0xa00:'viewport_x',0xa04:'viewport_y',0xa70:'depth_mask',0xa74:'depth_test'}


def collect(commands, wanted):
    state = {}
    result = {}
    for c in commands:
        method = c['command'] & 0xffff
        if method in FIELDS:
            state[FIELDS[method]] = c['argument']
        if c['index'] in wanted:
            result[c['index']] = state.copy()
    return result


def main():
    report = ROOT/'reports/v0.3.2'; report.mkdir(parents=True,exist_ok=True)
    proof = json.loads((ROOT/'reports/v0.3.1/native-draw-proofs.json').read_text())
    wanted_records = set(proof['previously_edited_merged_sections_with_same_command_proof'])
    selected = [p for p in proof['proofs'] if p['cell']=='A32' and p['record_offset'] in wanted_records]
    capture = json.loads((ROOT/'reports/v0.3.1/rsx-capture-index.json').read_text())
    states = collect(capture['commands'], {i for p in selected for i in p['shared_draw_end_commands']})
    target = json.loads((ROOT/'reports/v0.3.0/A32-target.json').read_text())['package']
    sections = {s['record_offset']:s for s in target['static_sections']}
    output = []
    for p in selected:
        observations = []
        for index in p['shared_draw_end_commands']:
            s = states[index]
            observations.append(dict(command_index=index, register_state=s,
                                     viewport_width=s.get('viewport_x',0)>>16,
                                     viewport_height=s.get('viewport_y',0)>>16,
                                     color_writes_enabled=bool(s.get('targets',0) and s.get('color_mask',0))))
        output.append(dict(record=p['record_offset'], native_section=sections[p['record_offset']],
                           observations=observations,
                           color_enabled_commands=[o['command_index'] for o in observations if o['color_writes_enabled']]))
    result = dict(capture_sha256=proof['capture_sha256'], sections=output,
                  interpretation='Observed state writes before matched commands; viewport/color writes distinguish candidate color and depth-only passes. Depth/stencil rejection, occlusion, clipping, downstream composition and final visibility remain unresolved.')
    (report/'a32-draw-states.json').write_text(json.dumps(result,indent=2))
    print(json.dumps([dict(record=p['record'],triangles=p['native_section']['triangle_count'],
                           vertices=p['native_section']['vertex_count'],color_commands=p['color_enabled_commands'],
                           viewport_counts=dict(Counter(f"{o['viewport_width']}x{o['viewport_height']}" for o in p['observations']))) for p in output],indent=2))


if __name__=='__main__': main()
