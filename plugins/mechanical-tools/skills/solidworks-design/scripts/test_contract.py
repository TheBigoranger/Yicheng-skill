"""Offline review contracts."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import approval
import check


class Review(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder/'request.txt').write_text('材料为PETG', encoding='utf8')
        (self.folder/'proposal.json').write_text('{"option":"B","material":"PETG","names":{}}')
        self.terms = dict(revision='R2', mode='part', stages=['load'], cases=['tight'],
                          sample_ticks={'1':[0,1]}, clip_targets={}, na={},
                          rules=[dict(id='x',kind='max',unit='N',limit=8)])

    def review(self, **changes):
        (self.folder/'criteria.json').write_text(json.dumps(self.terms | changes))
        return approval.run(self.folder)

    def test_bad_contract_never_reaches_confirmation(self):
        for change in (dict(stages=[]), dict(cases=['tight','tight']), dict(rules=[]),
                       dict(sample_ticks={'2':[0,1]}), dict(sample_ticks={'1':[1,1]}),
                       dict(rules=self.terms['rules']*2),
                       dict(rules=[dict(self.terms['rules'][0],steps=[0])]),
                       dict(clip_targets={'wrong':{'tight':{'pinch':10}}})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.review(**change)
        self.assertFalse((self.folder/'review.md').exists())

    def test_force_pair_requires_resultant(self):
        x = self.terms['rules'][0]
        pair = [x, dict(x,id='y')]
        with self.assertRaisesRegex(ValueError,'resultant'):
            self.review(rules=pair)
        pair.append(dict(id='joint', kind='resultant', components=['x','y'], unit='N',
                         mode='simultaneous', angle_deg=90, limit=10))
        self.assertTrue(self.review(rules=pair)['sha256'])

    def test_edit_invalidates_confirmation(self):
        token = self.review()['sha256']
        with self.assertRaises(ValueError):
            approval.run(self.folder,token,'看起来不错')
        approval.run(self.folder,token,'确认方案 B 和判据')
        self.assertEqual(approval.approved(self.folder)['revision'],'R2')
        (self.folder/'request.txt').write_text('材料为PETG。尺寸改了。', encoding='utf8')
        with self.assertRaises(ValueError):
            approval.approved(self.folder)

    def test_handoff_between_fresh_processes(self):
        folder = self.folder
        terms = {**self.terms, 'na':dict.fromkeys(('fit','flex','friction'),'synthetic fixture')}
        (folder/'criteria.json').write_text(json.dumps(terms))
        cad = folder/'fixture.SLDPRT'
        cad.write_bytes(b'synthetic fixture for receipt binding')
        sha = hashlib.sha256(cad.read_bytes()).hexdigest()
        (folder/'design.json').write_text(json.dumps(dict(cad_sha256=sha,source='samples.csv',clip=None)))
        samples = folder/'samples.csv'
        samples.write_text('revision,cad_sha256,case,step,stage,tick,x_N\n'
                           f'R2,{sha},tight,1,load,0,5\nR2,{sha},tight,1,load,1,6\n')

        def invoke(script,*args):
            return subprocess.run([sys.executable,'-B','-X','utf8',script,*args],
                                  cwd=folder,capture_output=True,encoding='utf8')

        seen = json.loads(invoke(approval.__file__,'.').stdout)['sha256']
        def part(destination):
            return invoke(check.__file__,'part','R2',cad.name,destination,'--spec','design.json')

        self.assertIn('await option',part('out').stderr)
        self.assertFalse((folder/'out/evidence.json').exists())
        reply = ('--reply','确认方案 B 和判据')
        self.assertNotEqual(invoke(approval.__file__,'.','--seen','0'*64,*reply).returncode,0)
        self.assertEqual(invoke(approval.__file__,'.','--seen',seen,*reply).returncode,0)
        proof = part('accepted')
        self.assertEqual(proof.returncode,0,proof.stderr)
        verify = (check.__file__,'verify','R2','accepted/evidence.json','part')
        self.assertEqual(json.loads(invoke(*verify).stdout),json.loads(proof.stdout))
        samples.write_text(samples.read_text().replace(',6\n',',9\n'))
        self.assertIn('changed file',invoke(*verify).stderr)


if __name__ == '__main__':
    unittest.main()
