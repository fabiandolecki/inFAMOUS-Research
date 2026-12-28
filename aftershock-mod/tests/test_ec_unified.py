"""Regression gates for the additive unified reconstruction."""
import json,sys,unittest,gzip
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from ec_shared import DEST,OUT,ROOT,M,NAMES,read,checked,draws,core_index,key

class Unified(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads(gzip.decompress((DEST/'shared.json.gz').read_bytes()))
    def test_draws(self):
        self.assertTrue((M.EXP/'core.xpp').is_file())
        p=M.Package('core',NAMES)
        a=read('C18')
        lights,evidence=draws(p,a,checked('C18')[a['payload']:],core_index(p))
        self.assertEqual(evidence,self.data['draws'])
        self.assertEqual(len(lights),12)
        self.assertEqual(len({tuple(x[:2]) for x in evidence['resolved']}),28)
        for frame in json.loads((OUT/'draw_validation.json').read_bytes())['frames']:
            self.assertFalse(any(r['fits'] and r['best'][0]['path']==[568,37] and r['best'][0]['cell']=='C18' and r['best'][0]['component']=='wf_gas_station_sign' for r in frame['draws']))
    def test_a32(self):
        rows=[x for x in self.data['cells']['A32'] if x[0]==0x155570]
        self.assertEqual({x[1] for x in rows},{15891088})
        self.assertEqual(self.data['bank']['15891088']['triangles'],160)
    def test_bridges(self):
        rows=json.loads((DEST/'bridges.json').read_bytes())['rows']
        self.assertEqual(sum('broken' in x['label'] for x in rows),5)
        self.assertEqual(len(rows),14)
        self.assertEqual(len({x['png'] for x in rows}),8)
        self.assertTrue(all((ROOT/x['png']).is_file() for x in rows))
    def test_city(self):
        self.assertEqual(len(self.data['cells']),99)
        for c in self.data['cells']:
            bindings=json.loads((DEST/(c+'.json')).read_bytes())['sections']
            self.assertTrue(any(b['png'] and b['valid'] for b in bindings.values()))
        audit=json.loads((ROOT/'exports/empire/scene/Empire_Unified_99.json').read_bytes())
        self.assertTrue(audit['reopened'])
        self.assertEqual(audit['verified']['sectors'],99)
        self.assertGreater(audit['verified']['visible_textured'],13000000)
        self.assertEqual(audit['stats'].get('validated_mesh_repairs',0),0)
