"""Offline synthetic captures. No Figma, system clipboard, SDK, network or browser."""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import tempfile
import unittest
import zlib

ENTRY = Path(__file__).resolve().parents[1] / 'skills/figma-design-handoff/scripts/copy_page.py'
spec = importlib.util.spec_from_file_location('copy_page', ENTRY)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def frame(label, offset):
    rect = dict(x=offset, y=0, width=120, height=72)
    area = dict(rect, width=60, height=21)
    text = dict(nodeType=3, rect=dict(area), text='测试 12', lineCount=1)
    box = dict(nodeType=1, tag='SPAN', styles={'fontFamily':'"PingFang SC"'},
               rect=area, childNodes=[text])
    return dict(nodeType=1, tag='DIV', attributes={'aria-label':label}, rect=rect,
                childNodes=[box])


def clip(boards):
    tree = dict(version=2, fonts={'pingfang sc':{'familyName':'PingFang SC'}},
                root=dict(rect=dict(x=0,y=0,width=144*len(boards),height=72),childNodes=boards))

    def encode(x):
        return base64.b64encode(json.dumps(x).encode())

    return (b'<span data-metadata="<!--(figmeta)' + encode({'dataType':'h2d'}) +
            b'(/figmeta)-->"></span><span data-h2d="<!--(figh2d)' +
            encode(tree) + b'(/figh2d)-->"></span>')


def png(w,h):
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,0,0,0,0))+
            chunk(b'IDAT',zlib.compress(bytes((w+1)*h)))+chunk(b'IEND',b''))


class FigmaCopyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.out = self.base/'page.html'
        self.boards = [frame(name,i*144) for i,name in enumerate(['甲','乙','丙'])]
        self.expected = [(name,120,72) for name in ['甲','乙','丙']]
        for i in range(3):
            (self.base/f'{i+1:02d}.png').write_bytes(png(120,72))

    def build(self, n, raw=None, align=False):
        (self.base/'capture.txt').write_bytes(clip(self.boards[:n]) if raw is None else raw)
        return tool.build(self.base,self.out,'测试 </script>',self.expected[:n],['PingFang SC'],align)

    def test_single_and_preserve_existing(self):
        status=self.build(1)
        self.assertEqual(status['payload'],status['source'])
        self.assertEqual(len(status['boards']),1)
        text=self.out.read_text(encoding='utf8')
        self.assertIn('测试 &lt;/script&gt;',text)
        self.assertNotIn('测试 </script>',text)
        self.assertIn("new ClipboardItem({'text/html':blob})",text)
        self.assertNotIn('clipboard.read',text)
        with self.assertRaises(FileExistsError):
            self.build(1)

    def test_batch_has_one_unchanged_payload(self):
        report=self.build(3)
        data=re.findall(rb'id="batch">([^<]+)<',self.out.read_bytes())
        self.assertEqual(len(data),1)
        self.assertEqual(base64.b64decode(data[0]),clip(self.boards))
        self.assertEqual(report['page'],hashlib.sha256(self.out.read_bytes()).hexdigest())

    def test_reject_plain_html_and_concatenation(self):
        for data in [b'<img>',clip(self.boards)*2]:
            with self.assertRaises(ValueError):
                self.build(3,data)

    def test_wrong_order_dimensions_count_or_position(self):
        for expected in [self.expected[::-1],self.expected[:2],[('甲',240,72)]+self.expected[1:]]:
            with self.assertRaises(ValueError):
                tool.checked_batch(clip(self.boards),expected,['PingFang SC'])
        self.boards[1]['rect']['x']=119
        with self.assertRaises(ValueError):
            self.build(3)

    def test_align_only_independent_single_line_text(self):
        text=self.boards[0]['childNodes'][0]['childNodes'][0]
        text['rect']['width']=59.25
        with self.assertRaises(ValueError):
            self.build(1)
        text['lineCount']=2
        with self.assertRaises(ValueError):
            self.build(1,align=True)
        text['lineCount']=1
        self.assertEqual(self.build(1,align=True)['boards'][0]['aligned'],1)

    def test_no_coordinate_rounding(self):
        self.boards[0]['childNodes'][0]['rect']['x']=0.5
        with self.assertRaises(ValueError):
            self.build(1,align=True)

    def test_require_editable_text_and_font(self):
        self.boards[0]['childNodes'][0]['styles']['fontFamily']='Arial'
        with self.assertRaises(ValueError):
            self.build(1)
        self.boards[0]['childNodes']=[]
        with self.assertRaises(ValueError):
            self.build(1)

    def test_svg_time_and_unexpected_resources(self):
        children=self.boards[0]['childNodes']
        children.append(dict(tag='SVG',nodeType=1,rect=self.boards[0]['rect'],
                             content='<svg><text font-family="Inter">09:41</text></svg>'))
        with self.assertRaises(ValueError):
            self.build(1)
        children.pop()
        self.boards[0]['attributes']['href']='https://example.invalid/'
        with self.assertRaises(ValueError):
            self.build(1)

    def test_reject_outdated_preview(self):
        (self.base/'03.png').write_bytes(png(72,120))
        with self.assertRaises(ValueError):
            self.build(3)
        self.assertFalse(self.out.exists())


if __name__=='__main__':
    unittest.main()
