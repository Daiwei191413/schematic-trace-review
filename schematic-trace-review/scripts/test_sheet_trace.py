"""Synthetic regression tests. Python standard library, no EDA data."""
from copy import deepcopy
from pathlib import Path
import unittest, tempfile
from trace_demo import example
from schematic_trace import inspect, validate, compare
from trace_rules import candidates
from sheet_guard import compare_pages

class TraceTests(unittest.TestCase):
    def diff(self,a,b):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            return compare(inspect(a,folder/'before',None),inspect(b,folder/'current',None),folder)
    def test_empty_page_removed_with_equal_pin_count(self):
        b=example(True)
        b['pages'].pop(0)
        self.assertEqual(len(b['pins']),6)
        with self.assertRaises(ValueError):validate(b,None)
    def test_wrong_name_same_count(self):
        with self.assertRaises(ValueError):compare_pages(['框图','A'],['未知','A'])
        with self.assertRaises(ValueError):compare_pages(['框图','A'],['A','A'])
        compare_pages(['框图','A'],['A','框图'])
    def test_flat_id_is_local(self):
        a=example(False)
        b=deepcopy(a)
        b['nets']={str(int(k)+13):v for k,v in b['nets'].items()}
        self.assertFalse(any(self.diff(a,b)['pins'].values()))
        b['nets']['14']['name']='RENAMED'
        diff=self.diff(a,b)
        self.assertEqual(diff['pins']['renamed'],2)
        self.assertEqual(diff['pins']['membership'],0)
    def test_join_and_description(self):
        diff=self.diff(example(False),example(True))
        self.assertEqual(diff['pins']['membership'],4)
        self.assertEqual(diff['parts']['description'],1)
        self.assertEqual(diff['parts']['value'],0)
    def test_nominal(self):
        self.assertEqual(candidates(example(True)['parts']),[])
        self.assertEqual(len(candidates(example(False)['parts'])),1)
        self.assertEqual(candidates([dict(ref='C3',value='0.1uF',description='100 nF')]),[])
        self.assertEqual(len(candidates([dict(ref='U5',value='REG-3.3/X',description='LDO 1.8V')])),1)
    def test_nc_not_a_rewire(self):
        b=example(True)
        b['pins'][0]['nc']='1'
        d=self.diff(example(True),b)
        self.assertEqual((d['pins']['membership'],d['pins']['nc']),(0,1))
    def test_unresolved(self):
        a=example(False)
        a['unresolved']=[['1','unknown']]
        with self.assertRaises(ValueError):self.diff(a,example(True))
    def test_bad_pin(self):
        a=example(False)
        a['nets']['1']['pins'].append('U900.2')
        with self.assertRaises(ValueError):validate(a,None)
        a=example(False)
        a['pins'].append(a['pins'][0])
        with self.assertRaises(ValueError):validate(a,None)
if __name__=='__main__':unittest.main()

