"""Exercise the packaged renderer using temporary synthetic projects only."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'skills/design-course-navigator/scripts/build_archive.py'


class ArchiveTest(unittest.TestCase):
    def call(self,*args,ok=True):
        cmd=[sys.executable,str(SCRIPT),str(self.root),*args]
        out=subprocess.run(cmd,text=True,capture_output=True)
        self.assertEqual(out.returncode==0,ok,out.stderr)
        return out

    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)/'模拟 学生项目'
        self.call('--init','改期与座位')
        self.source=self.root/'design-process.json'
        self.output=self.root/'设计过程档案.html'
        self.record=json.loads(self.source.read_text(encoding='utf8'))
        self.prototype=self.root/'样稿.html'
        self.prototype.write_text('<!doctype html><button>试选</button>',encoding='utf8')
        self.record['stages'][0]['views']=[{'label':'甲','files':['p']}]
        self.entry={'path':self.prototype.name,'label':'试选'}
        self.record['files']={'p':self.entry,'private':{'path':'不展示.txt','label':'不展示'}}

    def render(self,**options):
        self.source.write_text(json.dumps(self.record),encoding='utf8')
        return self.call(**options)

    def result(self):
        page=self.output.read_text(encoding='utf8')
        return json.loads(page.split('id="record">',1)[1].split('</script>',1)[0])

    def test_start_and_pause(self):
        self.call('--init','重复',ok=False)
        self.render()
        self.assertEqual(self.result()['stages'][1]['status'],'未开始')
        ledger=self.root/'course-decisions.json'
        ledger.write_text(json.dumps({'review':{'status':'paused'},'lowfi':{'status':'confirmed'}}))
        self.render()
        self.assertEqual(self.result()['stages'][-1]['status'],'已暂停')
        self.assertEqual(self.result()['stages'][1]['status'],'待核对')

    def test_no_overwriting_unrelated_work(self):
        self.output.write_text('handwritten')
        self.render(ok=False)
        self.assertEqual(self.output.read_text(),'handwritten')

    def test_attachment_and_isolation(self):
        unsafe='</script><b>学生的想法</b>'
        self.record['stages'][0]['quote']=unsafe
        self.render()
        raw=self.output.read_text(encoding='utf8')
        self.assertNotIn(unsafe,raw)
        self.assertNotIn('不展示',raw)
        self.assertIn("setAttribute('sandbox','allow-scripts')",raw)
        self.assertEqual(self.result()['stages'][0]['quote'],unsafe)
        self.assertEqual(base64.b64decode(self.result()['files']['p']['data']),self.prototype.read_bytes())

    def test_missing_and_changed_versions(self):
        self.entry['sha256']=hashlib.sha256(self.prototype.read_bytes()).hexdigest()
        self.prototype.write_text('new')
        self.render()
        self.assertNotIn('data',self.result()['files']['p'])
        self.prototype.unlink()
        self.render()
        self.assertEqual(len(self.result()['warnings']),1)

    def test_unshareable_paths_and_urls(self):
        for path in ('../private.txt','/private.txt','docs/clarifications/hidden.md',
                     'javascript:alert(1)','https://example.org/?token=simulated','设计过程档案.html'):
            with self.subTest(path=path):
                self.entry['path']=path
                self.render(ok=False)

    def test_link_exit(self):
        try:
            (self.root/'alias').symlink_to(self.root.parent,target_is_directory=True)
        except OSError:
            self.skipTest('symlinks unavailable')
        self.entry['path']='alias/sample.md'
        self.render(ok=False)

    def test_bad_timeline_preserves_last_good(self):
        self.record['decisions']=[{'question':'保留选座吗？','trail':[{'step':1,'view':1}]}]
        self.render()
        first=self.output.read_bytes()
        self.record['decisions'][0]['trail'][0]['view']=2
        self.render(ok=False)
        self.assertEqual(self.output.read_bytes(),first)

    def test_skip_partial_and_external_link(self):
        self.entry['path']='https://www.figma.com/design/example/file?node-id=2-1'
        self.record['stages'][1]['skip']='已确认已有结构'
        row=dict(status='confirmed',source='student',quote='使用手稿',version='S1',scope='当前页',
                 transcript='example.md',artifacts={'example':{}})
        (self.root/'course-decisions.json').write_text(json.dumps({'lowfi':row,'html':{'status':'partial'}}))
        self.render()
        x=self.result()
        self.assertEqual(x['stages'][1]['status'],'已确认跳过')
        self.assertEqual(x['stages'][3]['status'],'局部认可')
        self.assertEqual(x['files']['p']['link'],self.entry['path'])


if __name__=='__main__':
    unittest.main()
