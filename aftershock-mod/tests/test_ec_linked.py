"""Independent gates for ILNK references, station fits and connected read-back."""
import unittest,sys,json,gzip
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from ec_linked import directory,DEST,M,NAMES,checked,parse_xpp,OUT

class LinkedCity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit=json.loads((DEST/'connected_audit.json').read_bytes())
    def test_external_directory(self):
        self.assertTrue((M.EXP/'core.xpp').exists())
        core=M.Package('core',NAMES)
        bank,empty=directory(core)
        self.assertEqual((len(bank),len(empty)),(1843,0))
        raw=checked('C18');p=parse_xpp(raw)
        _,refs=directory(SimpleNamespace(pkg=p,d=memoryview(raw)[p.data_offset:]))
        self.assertEqual(len(refs),258)
        self.assertEqual(bank[refs[0x122c70]],(0x76d0180,0x766fc20,0xffffffff,0x731cb20))
        self.assertEqual(bank[refs[0x124710]],(0x7ceb0c0,0x7b734f0,0xffffffff,0x74189a0))
        self.assertNotEqual(refs[0x122c70],refs[0x124710])
    def test_world(self):
        a=self.audit
        self.assertEqual(a['linked']['refs'],a['linked']['validated']+sum(a['issues'].values()))
        self.assertEqual(a['cross']['native']['resolved']+a['cross']['native']['exceptional_hash_only'],1768)
        self.assertEqual(a['previous_inferred']['same_transform'],95951)
        self.assertEqual(a['previous_inferred']['changed_stream'],2800)
        self.assertEqual(a['verified']['sectors'],99)
    def test_runtime(self):
        self.assertEqual(self.audit['runtime']['total'],2400)
        for f in json.loads((OUT/'draw_validation.json').read_bytes())['frames']:
            r=json.loads((DEST/('linked_runtime_'+f['sha256'][:12]+'.json')).read_bytes())
            self.assertEqual(r['sha'],f['sha256'])
            self.assertEqual(len({x['cmd'] for x in r['rows']}),len(r['rows']))
            for x in r['rows']:
                for _,j,t,b in x['fits']:
                    self.assertLess(t,.05);self.assertLess(b,.0001)
    def test_evidence(self):
        rows=json.loads((DEST/'a32_final.json').read_bytes())
        self.assertEqual(len(rows),334)
        self.assertEqual(sum(x['final_distance']>100 for x in rows),6)
        self.assertTrue(all(x['final_distance']<=100 for x in rows if x['class']=='collision_supported'))
        self.assertFalse(any(x['final_object'].startswith('Review') for x in rows))
        self.assertLess(rows[0]['final_distance'],12)
    def test_visibility(self):
        selection=json.loads(gzip.decompress((DEST/'placement.json.gz').read_bytes()))
        support=json.loads((DEST/'linked_support.json').read_bytes())
        self.assertEqual(len(selection),99)
        for c,v in selection.items():
            self.assertLessEqual(set(v.get('Surface',[])),{j for i,j,d,n in support[c] if d<10 and n>.9})
            ids=[i for k in ('Surface','Captured','Review') for i in v.get(k,[])]
            self.assertEqual(len(ids),len(set(ids)))
            self.assertFalse(set(ids)&set(map(int,v['duplicates'])))
if __name__=='__main__':unittest.main()
