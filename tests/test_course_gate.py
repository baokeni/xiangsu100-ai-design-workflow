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
OPS = {'lowfi':['brief'], 'prototype':['brief','framework'], 'highfi-intake':['lowfi'], 'visual-direction':['lowfi','spec'],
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
        method = {
            'options': {'A': '直接用 HTML 做能切换日期的页面。',
                        'B': '先出整页效果图，交互稍后还原。',
                        'C': '页面用 HTML，单独生成头图并接入。'},
            'recommended': 'A', 'reason': '此页要试选日期和票价联动，已有插画可以沿用。',
            'selected': 'A',
        }
        transcripts.extend(['学生：已定暖色。', *method['options'].values(),
                            'AI：推荐 A。'+method['reason'], '学生：按推荐开始。'])
        (self.root/'transcript').write_text('\n'.join(transcripts),encoding='utf-8')
        self.rows = {key: {'status':'confirmed','version':'v1','scope':'all','source':'student',
                     'transcript':'transcript','quote':'student confirms','artifacts':{'input':artifact}}
                     for group in OPS.values() for key in group}
        self.rows['brief'].update(rounds=rounds,artifacts={'brief':artifact,'flow':artifact})
        self.rows['framework'].update(basis={'brief':{'version':'v1','scope':'all'}},
                                       options={'A':'按需查找','B':'逐档浏览','C':'横向比较'},selected='B + C')
        self.rows['spec'].update(adoption='partial',spec_version='1.1.2',adopted_parts='icons')
        self.rows['direction']['basis']={k:{'version':'v1','scope':'all'} for k in ('spec','lowfi')}
        self.rows['direction'].update(method=method, quote='按推荐开始。')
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

    def test_legacy_direction_only_needs_method_for_new_generation(self):
        direction = self.rows['direction']
        saved = direction.pop('method')
        for op in OPS:
            with self.subTest(op=op):
                self.assertEqual(self.run_gate(op),2 if op=='generate' else 0)
        direction['method'] = saved
        self.assertEqual(self.run_gate('generate'),0)

    def test_method_requires_three_explanations_recommendation_and_choice(self):
        direction = self.rows['direction']
        saved = direction['method']
        for key, value in [('options', {'A':'x','B':'y'}),
                           ('options',dict.fromkeys('ABC',saved['options']['A'])),
                           ('options',{**saved['options'],'B':'未展示的方式'}),
                           ('recommended','A/B'), ('reason',' '), ('reason','未给出的理由'),
                           ('selected',None), ('selected','D')]:
            with self.subTest(key=key,value=value):
                direction['method'] = {**saved,key:value}
                self.assertEqual(self.run_gate('generate'),2)

    def test_only_later_approval_allows_run_and_student_may_change_method(self):
        direction = self.rows['direction']
        proof = self.root/'started'
        cmd = ['--run',sys.executable,'-c','import pathlib,sys;pathlib.Path(sys.argv[1]).touch()',str(proof)]
        transcript = self.root/'transcript'
        text = transcript.read_text(encoding='utf-8')
        transcript.write_text(text.replace('AI：推荐 A。','学生：好的\nAI：推荐 A。'),encoding='utf-8')
        for quote in ('已定暖色。', '好的'):
            direction['quote'] = quote
            self.assertEqual(self.run_gate('generate',cmd),2)
            self.assertFalse(proof.exists())
        with transcript.open('a', encoding='utf-8') as f:
            f.write('\n学生：好的')
        self.assertEqual(self.run_gate('generate'),0)
        direction['method']['selected'] = 'C'
        direction['quote'] = '改用 C，开始做这页和头图。'
        with transcript.open('a',encoding='utf-8') as f:
            f.write('\n学生：'+direction['quote'])
        for status in ('partial','pending'):
            direction['status'] = status
            self.assertEqual(self.run_gate('generate',cmd),2)
            self.assertFalse(proof.exists())
        direction['status'] = 'confirmed'
        self.assertEqual(self.run_gate('generate',cmd),0)
        self.assertTrue(proof.exists())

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

    def test_legacy_holds_allow_discussion_and_student_resolution(self):
        self.rows['route_holds'] = [dict(version='v1', scope='all', blocker='拿不准')]
        self.assertEqual(self.run_gate('highfi-intake'),0)
        self.assertEqual(self.run_gate('visual-direction'),0)
        self.assertEqual(self.run_gate('generate'),2)
        del self.rows['route_holds'][:]
        self.rows['direction']['status']='paused'
        self.assertEqual(self.run_gate('generate'),2)
        self.rows['direction']['status']='confirmed'
        self.assertEqual(self.run_gate('generate'),0)

    def test_framework_does_not_block_student_work(self):
        original = self.rows.pop('framework')
        self.assertEqual(self.run_gate('highfi-intake'), 0)
        self.assertEqual(self.run_gate('prototype'), 2)
        for field,value in [('selected',' '),('options',dict.fromkeys('ABC','重复')),
                            ('options',{'A':'表格'}),('status','partial'),('basis',{})]:
            self.rows['framework'] = {**original,field:value}
            self.assertEqual(self.run_gate('prototype'),2)

    def test_no_restart_of_paused_work(self):
        for op,target in [('lowfi','lowfi'),('prototype','lowfi'),('highfi-intake','spec'),
                          ('visual-direction','direction'),('generate','highfi'),
                          ('tune','html'),('figma','design'),('review','review')]:
            row=self.rows[target]
            row['status']='paused'
            self.assertEqual(self.run_gate(op),2)
            row['paused_on']={'version':'v1','scope':'all'}
            self.assertEqual(self.run_gate(op),2)
            row['paused_on']['scope']='unrelated'
            self.assertEqual(self.run_gate(op),0)
            row.pop('paused_on')
            row['status']='confirmed'

    def test_scope_local_and_stop(self):
        for k,op in [('html','figma'),('design','review'),('review','close')]:
            for state in ('paused','partial','pending','revision'):
                self.rows[k]['status']=state
                self.assertEqual(self.run_gate(op),2)
            self.rows[k]['status']='confirmed'
        self.rows['design']['artifacts']['node']['path']='https://figma.com/design/test/a?node-id='
        self.assertEqual(self.run_gate('review'),2)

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
