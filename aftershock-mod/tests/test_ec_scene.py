"""Offline regressions against verified BCUS98119 inputs and saved capture observations."""
import sys, unittest, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import ec_scene as ec
import numpy as np
from ec_validate import solve,affine

class EmpireScene(unittest.TestCase):
    def test_nested(self):
        grid=json.loads(ec.GRID.read_text())['cells']
        v=ec.decode('A32',ec.checked('A32'),grid['A32'])
        self.assertEqual(v['stats']['root_records'],881)
        self.assertEqual(v['stats']['sections'],536)
        self.assertEqual(v['stats']['legacy_omitted'],0)
        self.assertTrue(any(row[1]==[870,42] for row in v['instances']))
        node=v['nodes'][0x126480]
        self.assertEqual((node['link_count'],node['matrix_count'],node['section_count']),(4763,3013,468))

    def test_no_secondary(self):
        c='B31'
        grid=json.loads(ec.GRID.read_text())['cells']
        v=ec.decode(c,ec.checked(c),grid[c])
        self.assertEqual((v['stats']['root_records'],v['stats']['root_secondary_count']),(236,0))
        with self.assertRaises(ValueError):
            ec.proxy_rows(memoryview(ec.checked(c))[v['payload']:],v['root_wrapper'],v['root_start']+75)

    def test_capture(self):
        r=json.loads((ec.OUT/'draw_validation.json').read_text())
        self.assertEqual(len(r['frames']),7)
        self.assertEqual(sum(f['accepted'] for f in r['frames']),1316)
        self.assertLess(max(f['max_errors'][0] for f in r['frames']),.005)
        self.assertGreater(r['controls']['A32']['world'][0],60600)
        self.assertLess(r['controls']['C18']['world'][0],.003)
        f=r['frames'][0]
        data=json.loads((ec.OUT/'20261127194942.json').read_text())
        m=next(d['matrix'] for d in data['draws'] if d['cmd']==181801)
        observed=solve(np.array(f['camera']),np.array(m).T)
        candidates=[affine(x)[:3] for x in ec.read('C18')['instances'] if x[0]==1510800]
        self.assertEqual(len(candidates),4)
        self.assertEqual(sum(np.linalg.norm(observed-x)<.005 for x in candidates),1)

    def test_grid_and_proxy(self):
        g=json.loads(ec.GRID.read_text())
        self.assertEqual((g['regular_count'],g['exceptional_count'],len(g['edges'])),(99,12,227))
        for a,b in g['edges']:
            delta=np.subtract(g['cells'][a]['center'],g['cells'][b]['center'])
            self.assertAlmostEqual(float(np.linalg.norm(delta[:2])),7000*np.sqrt(3),delta=.02)
        r=json.loads((ec.OUT.parent/'catalog/proxy.json').read_text())
        self.assertEqual(len(r['sections']),2810)
        self.assertEqual(len(r['instances']),3703)
        self.assertEqual(len({x['section'] for x in r['instances'] if x['matrix']==0}),2810)
        v=json.loads((ec.OUT/'landmarks.json').read_text())['A32/870']['controls']
        self.assertEqual([v[k]['under_10'] for k in ('native','raw','transpose','no_grid')],[45,1,0,0])

if __name__=='__main__': unittest.main()
