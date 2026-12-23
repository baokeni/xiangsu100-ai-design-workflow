"""Run with python3 tests/test_course_gate.py. All records are synthetic fixtures."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/design-course-navigator/scripts/course_gate.py'
OPS = {'lowfi':['brief'], 'highfi-intake':['lowfi'], 'visual-direction':['lowfi','spec'],
       'generate':['lowfi','spec','direction'], 'tune':['highfi'], 'figma':['html'],
       'review':['design'], 'close':['review']}


class CourseGateTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ledger = self.root/'ledger.json'
        (self.root/'input').write_bytes(b'v1')
        artifact = {'path':'input','sha256':hashlib.sha256(b'v1').hexdigest()}
        rounds = [[{'question':f'question {i}.{j}', 'answer':f'answer {i}.{j}'} for j in range(3)] for i in range(3)]
        transcripts = ['student confirms', 'use two rounds']
        for group in rounds:
            for item in group:
                transcripts.extend(item.values())
        (self.root/'transcript').write_text('\n'.join(transcripts),encoding='utf-8')
        self.rows = {key: {'status':'confirmed','version':'v1','scope':'all','source':'student',
                     'transcript':'transcript','quote':'student confirms','artifacts':{'input':artifact}}
                     for group in OPS.values() for key in group}
        self.rows['brief'].update(rounds=rounds,artifacts={'brief':artifact,'flow':artifact})
        self.rows['spec'].update(adoption='partial',spec_version='1.1.2',adopted_parts='icons')
        self.rows['direction']['basis']={k:{'version':'v1','scope':'all'} for k in ('spec','lowfi')}
        self.rows['design']['artifacts']={'node':{'path':'https://www.figma.com/design/test/title?node-id=1-2','reviewed_version':'v1'}}

    def run_gate(self, op, extra=()):
        self.ledger.write_text(json.dumps(self.rows),encoding='utf-8')
        argv=[sys.executable,str(SCRIPT),op,str(self.ledger)]
        for key in OPS[op]:
            argv += ['--expect', key, 'v1', 'all']
        result=subprocess.run(argv+list(extra),capture_output=True,text=True)
        return result.returncode

    def test_confirmed_transitions(self):
        for op in OPS:
            with self.subTest(op=op):
                self.assertEqual(self.run_gate(op),0)

    def test_every_direct_entry_requires_predecessor(self):
        for op,keys in OPS.items():
            for key in keys:
                with self.subTest(op=op,key=key):
                    old=self.rows.pop(key)
                    self.assertEqual(self.run_gate(op),2)
                    self.rows[key]=old

    def test_quote_scope_and_revision(self):
        original=copy.deepcopy(self.rows['html'])
        for field,value in [('status','partial'),('status','revision'),('scope','color'),('version','v0'),
                            ('source','attachment'),('source','simulation'),('quote','missing quote')]:
            with self.subTest(field=field,value=value):
                self.rows['html']={**original,field:value}
                self.assertEqual(self.run_gate('figma'),2)

    def test_changed_file_blocks_execution(self):
        (self.root/'input').write_text('new revision')
        proof=self.root/'executed'
        cmd=['--run',sys.executable,'-c','import pathlib,sys;pathlib.Path(sys.argv[1]).touch()',str(proof)]
        self.assertEqual(self.run_gate('figma',cmd),2)
        self.assertFalse(proof.exists())
        (self.root/'input').write_bytes(b'v1')
        self.assertEqual(self.run_gate('figma',cmd),0)
        self.assertTrue(proof.exists())

    def test_route_hold_precedes_generation_even_with_existing_approval(self):
        self.rows['route_holds'] = [dict(version='v1', scope='all', page='套餐页', task='选择套餐',
                                        routes='A 直接 HTML 或 C 混合', blocker='价格对比与头图难以取舍')]
        proof = self.root/'generated'
        cmd = ['--run',sys.executable,'-c','import pathlib,sys;pathlib.Path(sys.argv[1]).touch()',str(proof)]
        for op in ('highfi-intake', 'visual-direction', 'generate'):
            with self.subTest(op=op):
                self.assertEqual(self.run_gate(op,cmd),3)
                self.assertFalse(proof.exists())
        self.rows['route_holds'][0]['scope'] = 'other page'
        self.assertEqual(self.run_gate('generate',cmd),0)
        self.assertTrue(proof.is_file())

    def test_rounds_and_two_deliverables(self):
        brief=self.rows['brief']
        brief['rounds'][0].pop()
        self.assertEqual(self.run_gate('lowfi'),2)
        brief['cadence_override']={'source':'student','quote':'use two rounds','transcript':'transcript'}
        self.assertEqual(self.run_gate('lowfi'),0)
        del brief['artifacts']['flow']
        self.assertEqual(self.run_gate('lowfi'),2)

    def test_spec_direction_and_figma_are_separate(self):
        del self.rows['spec']['adopted_parts']
        self.assertEqual(self.run_gate('visual-direction'),2)
        self.rows['spec']['adoption']='none'
        self.assertEqual(self.run_gate('visual-direction'),0)
        self.rows['direction']['basis']['spec']['version']='previous'
        self.assertEqual(self.run_gate('generate'),2)
        self.rows['design']['artifacts']['node']['path']='https://www.figma.com/design/test/title'
        self.assertEqual(self.run_gate('review'),2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
