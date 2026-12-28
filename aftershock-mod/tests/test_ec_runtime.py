"""Runtime reconstruction evidence and negative controls."""
import sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from ec_visibility import load,gz
from ec_two_stage import chain

class Runtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.a=load('runtime_audit.json')
    def test_calibration(self):
        g=load('gurney_pose.json')
        self.assertEqual(len(g['rows']),28)
        self.assertEqual(sum(x['calibration'] for x in g['rows']),1)
        self.assertEqual({x['link'] for x in g['rows']},{97,98,99,100})
        self.assertGreater(self.a['gurney_omit_min'],24)
        self.assertLess(self.a['max_gurney_error'][0],.001)
        extra=load('secondary_models.json')['rows']
        self.assertEqual({x[3] for x in extra if x[2]=='Gurney'},set(range(97)))
    def test_shader_controls(self):
        sha,_,_,sig,*_=load('two_stage.json')[0]
        prog=gz('main_'+sha[:12]+'.json.gz')['programs'][sig]
        self.assertTrue(chain(prog))
        self.assertFalse(chain([w for w in prog if (w[1]>>12)&1023!=259]))
        self.assertFalse(chain([w for w in prog if (w[1]>>12)&1023!=266]))
    def test_disjoint_draws(self):
        self.assertEqual(self.a['baseline'],2400)
        self.assertEqual(self.a['total_without_new_anchor'],10275)
        self.assertEqual(sum(self.a['two_stage'].values()),7848)
        self.assertGreater(self.a['projection_controls']['submitted_outside'],0)
    def test_variants(self):
        self.assertEqual(len(self.a['posters']),9)
        self.assertEqual(set(self.a['posters'].values()),{7})
        self.assertEqual(self.a['pairs']['paired'],15976)
        self.assertEqual(self.a['placements']['Hero variants'],15967)
    def test_gaps(self):
        rows=load('runtime_gaps.json')['samples']
        self.assertEqual(len(rows),776)
        self.assertEqual(sum(r['distance']>100 for r in rows),617)
        a=[r for r in rows if r['cell']=='A32']
        self.assertEqual(len(a),6)
        self.assertEqual({r['instance'] for r in a},{2805,2806,4295})
        self.assertTrue(all(r['distance']<66 and r['object']=='Corroborated A32' for r in a))
    def test_export(self):
        self.assertEqual(self.a['verified']['sectors'],99)
        self.assertEqual(self.a['visible_added'],sum(self.a['faces'][k] for k in ('Drawn','Corroborated','Gurney','Fixture')))
        self.assertEqual(sum(self.a['faces'].values())-self.a['faces']['Gurney']-self.a['faces']['Fixture'],22595989)
if __name__=='__main__':unittest.main()
