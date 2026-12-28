import sys,unittest,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from ec_gate import link_pass,gate_kind,load,ROOT
class SelectorTests(unittest.TestCase):
    def test_native_anchors(self):
        raw=(ROOT/'staging/disc-files/PS3_GAME/USRDIR/EBOOT.elf').read_bytes()
        word=lambda a:struct.unpack_from('>I',raw,a-65536)[0]
        self.assertEqual(word(0x113e7c),0x54c604fe)
        self.assertEqual(word(0x1122c8),0x60000040)
        toc=0x78bf78
        self.assertEqual(word(word(toc-0x7e0c)-0x7fc0),0x437f0000)
        self.assertEqual(word(word(toc-0x7de0)-0x7fb0),0x3f800000)
    def test_mask(self):
        for mask in range(16):
            self.assertEqual(link_pass(0x1000,0,0,255,5,mask,0),bool(mask&14))
            self.assertEqual(link_pass(0x800,0,0,255,5,mask,0),bool(mask&1))
            self.assertFalse(link_pass(0x8000,0,0,255,5,mask,255))
    def test_interpolation(self):
        for seed in range(256):
            level=(51*seed+255*(256-seed))//256
            self.assertTrue(link_pass(0,51,255,255,seed,0,level))
            self.assertFalse(link_pass(0,51,255,255,seed,0,level-1))
            self.assertFalse(link_pass(0,255,51,255,seed,0,level))
            self.assertTrue(link_pass(0,255,51,255,seed,0,level-1))
            self.assertEqual(link_pass(0,0,0,153,seed,0,0,57),((seed+57)&255)<=153)
    def test_unconditional(self):
        for seed in range(256):
            self.assertTrue(link_pass(0,0,0,255,seed,0,0))
        self.assertEqual(gate_kind(4,0,0,255),'unconditional')
        self.assertEqual(gate_kind(0,0,0,254),'threshold')
    def test_evidence(self):
        s=load('selector_audit.json')
        self.assertEqual(sum(s['hidden_gate_faces'].values()),22525512)
        self.assertEqual(s['total_unique'],10506)
        self.assertEqual(sum(s['remaining'].values()),297)
        self.assertEqual(sum(s['equivalent_only'].values()),34)
        self.assertEqual(s['cutouts'],dict(prior=72,added=72))
        self.assertEqual(s['gap_samples']['after'],561)
        self.assertEqual(s['gap_samples']['remaining_c10'],19)
        self.assertEqual(s['verified']['sectors'],99)
