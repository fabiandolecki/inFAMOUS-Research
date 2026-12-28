"""Staged-original collision validation. No archive or emulator access."""
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import ec_collision as ec
from ec_collision_alignment import transfer
from ec_collision_embedded import embedded
from native_scene import parse_records


class TestCollision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.labels = ec.names()
        cls.raw = ec.SOURCES['C18'].read_bytes()
        cls.c18 = ec.parse(cls.raw,'C18',cls.labels)

    def test_regression_c18(self):
        stats = ec.summary(self.c18)
        self.assertEqual((stats['records'],stats['active_planes'],stats['exported_faces'],
                          stats['directed_edges']),(106,9551,9489,33142))
        self.assertLess(stats['max_plane_error'],.001)
        records = self.c18['records']
        self.assertEqual(len(records[3]['vertices']),8379)
        self.assertEqual(len(records[6]['vertices']),104)
        self.assertEqual(records[52]['offsets']['vertices'],0xb1e80)
        self.assertEqual(records[52]['faces'][0],[0,1,2])
        self.assertEqual(records[52]['faces'][2],[2,3,5,4])
        self.assertEqual(records[3]['surface_table'][1]['name'],'pm_pier_building_1')

    def test_fail_closed(self):
        r = self.c18['records'][52]
        base = self.c18['payload_file_offset']
        # Corrupt one pointer, reciprocal edge, plane and tree link in memory.
        for off, fmt, value in [(r['offset']+16,'>I',0),
                                (r['offsets']['edges']+6,'>H',9),
                                (r['offsets']['planes']+12,'>f',42.),
                                (r['offsets']['tree']+14,'>H',2)]:
            with self.subTest(offset=off):
                buf = bytearray(self.raw)
                struct.pack_into(fmt,buf,base+off,value)
                with self.assertRaises(ValueError):
                    ec.parse(buf,'C18',self.labels)

    def test_embedded(self):
        raw = ec.SOURCES['A32'].read_bytes()
        group = next(g for g in embedded(raw,'A32',self.labels) if g['wrapper']=='WF_BFP_G_1001')
        self.assertEqual(group['scene_candidates'],[870])
        self.assertEqual(group['pointers'][0],dict(at=0x1a06f0, first=0x1a2cc0,count=4))
        self.assertEqual(len(group['records']),19)
        self.assertEqual(group['records'][2]['name'],'PHYS_BUILDING_ROOF')
        self.assertEqual(group['local_overlap']['vertex_hits'],99)

    def test_held_out(self):
        raw = ec.SOURCES['A16'].read_bytes()
        z = parse_records(raw,self.labels,'A16')[1][1579]
        v = np.asarray(ec.parse(raw,'A16',self.labels)['records'][248]['vertices'])
        model=(v-z.translation) @ np.linalg.inv(np.asarray(z.basis).reshape(3,3))
        counts={'A16':13,'A32':18,'C14':3,'C15':11,'C18':3}
        for sector,path in ec.SOURCES.items():
            with self.subTest(sector=sector):
                raw=path.read_bytes()
                objects=ec.parse(raw,sector,self.labels)['records']
                scene=parse_records(raw,self.labels,sector)[1]
                matches=transfer(model,scene,objects)
                test=[m['scores'] for m in matches if sector!='A16' or m['scene']!=1579]
                self.assertEqual(len(test),counts[sector])
                self.assertEqual(len({s['stored_row']['best_record'] for s in test}),len(test))
                for s in test:
                    self.assertLess(s['stored_row']['best_max_distance'],.001)
                    self.assertGreater(s['stored_row']['second_max_distance'],100)
                    for method in ['raw','translation_only','transposed_row']:
                        self.assertGreater(s[method]['best_max_distance'],.01)


if __name__=='__main__':
    unittest.main()
