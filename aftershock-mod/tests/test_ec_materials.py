"""Offline regression checks on the staged records. No archive access."""
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import ec_materials as ec
from ec_material_capture import summary


class MaterialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.names = ec.MANIFEST.read_text('utf-8', errors='replace').splitlines()
        cls.sign = ec.Package('C18', cls.names)
        cls.park = next(row for row in ec.candidates(cls.sign) if row[0] == 0x16cad0)
        cls.capture = json.loads((ec.OUT/'capture.json').read_text())

    def test_sign_ownership(self):
        p = self.sign
        m = self.park[1]
        self.assertEqual(m, 0x4bbda0)
        mat = ec.material(p.d, m, self.names, *self.park[-2:])
        self.assertEqual(mat['shader'], 'deferred_normal_specular_cutout')
        self.assertEqual([s['texture_oid'] for s in mat['slots']], [69392,69168,69396])
        self.assertEqual(ec.primary(mat)['offset'], 0x4bbe74)
        self.assertEqual(p.recs[69392].index, 57)
        bad = bytearray(p.d)
        struct.pack_into('>I', bad, 0x4bbe74 + 8, m+16)
        with self.assertRaisesRegex(ValueError, 'Slot owner'):
            ec.material(bad, m, self.names, *self.park[-2:])

    def test_atlas(self):
        _, _, pos, _, n, _, tris, stride, uv, uv_stride, *_ = self.park
        self.assertEqual((n, tris, stride, uv-pos, uv_stride), (4,2,16,12,16))
        pairs = [ec.UV.unpack_from(self.sign.d, uv+16*i) for i in range(4)]
        self.assertEqual([round(v*256,2) for u,v in pairs], [159.25,159.25,58.25,58.25])
        self.assertEqual([round(u*256,2) for u,v in pairs], [74.06,1.59,74.06,1.59])
        self.assertGreater(ec.XYZ.unpack_from(self.sign.d, pos)[2], ec.XYZ.unpack_from(self.sign.d, pos+32)[2])

    def test_sign_dxt1_and_dxt5(self):
        from PIL import Image
        recs = self.sign.recs
        for oid in [69392, next(oid for oid,t in recs.items() if t.format==0x88)]:
            r = recs[oid]
            raw = self.sign.d[r.data_addr:r.data_addr + ec.heap.level_size(r.format,r.width,r.height,0)]
            ref = ec.decode.decode_dxt(raw, r.width, r.height, r.format)
            test = Image.frombytes('RGBA', (r.width,r.height), bytes(raw), 'bcn', r.format-0x85)
            self.assertEqual(bytes(ref), test.tobytes())

    def test_a16_biohazard_decal(self):
        p = ec.Package('A16', self.names)
        row = next(r for r in ec.candidates(p) if r[0]==0x169db0)
        self.assertEqual((row[7],row[8]-row[2]), (20,16))
        mat = ec.material(p.d, row[1], self.names, *row[-2:])
        self.assertEqual(ec.primary(mat)['texture_oid'], 12790)
        self.assertEqual(self.names[ec.U32.unpack_from(p.d, row[0])[0]], 'BIOHAZARD_DECAL_2')

    def test_capture(self):
        observations = self.capture['observations']
        total = summary(observations)
        self.assertEqual((total['sections'],total['uv'],total['combined_commands']), (567,562,1019))
        self.assertTrue(all(c['slot_byte_0d']==c['control0_bits_4_6'] for c in total['control']))
        self.assertEqual(sum(c['rows'] for c in total['control']), 4733)
        sign, = [r for r in observations if r['command']==111543]
        self.assertTrue(sign['primary_match'] and sign['uv_match'])
        self.assertEqual((sign['record_offset'],sign['primary_oid']), (0x16cad0,69392))
        self.assertFalse(any(r['uv_match'] for r in observations if r['cell']=='C15' and r['record_offset']==1943216))

    def test_reports(self):
        for cell in ec.STAGED:
            x = json.loads((ec.OUT/(cell+'.json')).read_text())
            self.assertEqual(x['package']['sha256'], ec.sha(ec.source(cell).read_bytes()))
            self.assertEqual(x['summary']['uv_invalid'], 0)
            for row in x['sections'].values():
                if row['png']:
                    self.assertTrue((ec.ROOT / row['png']).is_file())
            for m in x['materials'].values():
                for slot in m['slots']:
                    if not slot['bank']:
                        self.assertEqual(slot['texture_oid'], 0xffffffff)


if __name__ == '__main__':
    unittest.main()
