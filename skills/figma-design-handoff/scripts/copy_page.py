"""Build an offline copy button from one trusted Figma h2d v2 capture, not screenshots."""
import argparse
import base64
import hashlib
from html import escape
import json
from math import ceil
from pathlib import Path
import re
import struct
import sys
from xml.etree import ElementTree

ENVELOPE = re.compile(
    rb'<span data-metadata="<!--\(figmeta\)([A-Za-z0-9+/=]+)\(/figmeta\)-->"></span>'
    rb'<span data-h2d="<!--\(figh2d\)([A-Za-z0-9+/=]+)\(/figh2d\)-->"></span>')
DIM = ('x', 'y', 'width', 'height')


def check(test, message):
    if not test:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack(data):
    match = ENVELOPE.fullmatch(data)
    check(match, '需同一次捕获的完整 text/html，不能拼接多个剪贴板或使用普通 HTML。')
    meta, tree = (json.loads(base64.b64decode(g, validate=True)) for g in match.groups())
    check(meta.get('dataType') == 'h2d' and tree.get('version') == 2, '捕获格式变化，停止并重新核实官方能力。')
    for obj in (meta, tree):
        serialized = json.dumps(obj, ensure_ascii=False)
        check(not re.search(r'file:|/(?:Users|home)/|(?<![A-Za-z])[A-Z]:[\\/]|https?://(?!www\.w3\.org/(?:2000/svg|1999/xlink)\b)|\b(?:localhost|127\.0\.0\.1)\b', serialized, re.I),
              '发现外部地址或本地路径，请先在副本内嵌资源、清理隐私信息再捕获。')
    return match, tree


def rect(node, label):
    r = node['rect']
    check(isinstance(r, dict), label + '缺少元素边框。')
    result = tuple(r[k] for k in DIM)
    check(all(type(i) in (int, float) and i == int(i) for i in result),
          f'{label} 有小数坐标或尺寸 {result}，请修正转换副本后重捕获。')
    check(result[2] >= 0 and result[3] >= 0, label + '存在负尺寸。')
    for xy in r.get('quad', {}).values():
        check(all(float(xy[k]).is_integer() for k in ('x','y')), label + '有带小数的变换坐标。')
    return result


def family(value):
    return value.split(',')[0].strip(' "\'').casefold()


def inspect_frame(board, label, families, assets, align):
    counts = dict(text=0, svg=0, svg_text=0, images=0, aligned=0, elements=0)

    def inspect(node, parent=None, font=''):
        counts['elements'] += 1
        font = family(node.get('styles', {}).get('fontFamily', font))
        kind, tag = node['nodeType'], node.get('tag', '').upper()
        if kind == 3 and not node.get('text','').strip():
            return
        here = f"{label} 第 {counts['elements']} 个元素"
        if kind == 3:
            counts['text'] += 1
            check(font in families, f'{here} 文字字体未确认或不符，请核对苹方与例外范围。')
            r, p = node['rect'], parent['rect']
            if (align and node.get('lineCount') == 1 and len(parent['childNodes']) == 1
                    and not r.get('quad') and not p.get('quad') and 0 < r['width'] < p['width']
                    and ceil(r['width']) == p['width'] and all(r[k] == p[k] for k in ('x','y','height'))):
                # Browser text metrics can be narrower than the integer box by <1px.
                r['width'] = p['width']
                counts['aligned'] += 1
        if tag == 'SVG':
            counts['svg'] += 1
            content = node['content']
            check(not re.search(r'<!|<script\b|\son\w+\s*=', content, re.I), here+' SVG 需静态资源。')
            for el in ElementTree.fromstring(content).iter():
                if el.tag.rsplit('}',1)[-1] in ('text', 'tspan'):
                    check(family(el.get('font-family', '')) in families,
                          here+' SVG 文字需明确字体，包括状态栏时间。')
                    counts['svg_text'] += int(el.tag.rsplit('}',1)[-1]=='text')
        if tag == 'IMG':
            counts['images'] += 1
            src = node['attributes']['currentSrc']
            check(assets.get(src,{}).get('blob',{}).get('base64Blob'), here+' 图片缺少内嵌内容。')
        rect(node, here)
        for child in node.get('childNodes', []):
            inspect(child, node, font)

    inspect(board)
    check(counts['text'], label+' 缺少业务文字层，不接受整页截图。')
    return counts


def checked_batch(raw, expected, fonts, align=False):
    envelope, tree = unpack(raw)
    families = {family(v['familyName']) for v in tree['fonts'].values()}
    check(families and families <= {family(f) for f in fonts}, '捕获字体映射不符。请核实实际字体及授权例外。')
    root = tree['root']
    x, y, total, height = rect(root, '批次')
    check((x,y)==(0,0), '捕获根节点需在原点。')
    boards = [f for f in root['childNodes'] if f.get('nodeType')!=3 or f.get('text','').strip()]
    check(len(boards)==len(expected)>0, '画板数量与确认范围不一致。')
    check(len({label.strip() for label, _, _ in expected}) == len(boards), '请给各板明确且唯一的状态名称。')
    data, right = [], 0
    for board, (label,w,h) in zip(boards,expected):
        check(label.strip() and board['attributes'].get('aria-label')==label,
              '画板名称或顺序与已确认清单不符。')
        x,y,bw,bh = rect(board,label)
        check((bw,bh)==(int(w),int(h)) and bw>0 and bh>0, label+' 画板与原尺寸不符。')
        check(x>=right and y==0 and x+bw<=total and bh<=height, label+' 画板重叠、未顶对齐或超出范围。')
        right = x+bw
        data.append(dict(name=label,x=x,y=y,width=bw,height=bh,
                         **inspect_frame(board,label,families,tree.get('assets',{}),align)))
    if any(f['aligned'] for f in data):
        encoded = json.dumps(tree,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
        raw = raw[:envelope.start(2)] + base64.b64encode(encoded) + raw[envelope.end(2):]
    return raw,data


def build(folder, output, title, expected, fonts, align):
    check(output.suffix.lower()=='.html', '输出文件应为 .html。')
    original = (folder/'capture.txt').read_bytes()
    payload, boards = checked_batch(original,expected,fonts,align)
    cards = []
    for index, b in enumerate(boards,1):
        png = (folder/f'{index:02d}.png').read_bytes()
        w,h = int(b['width']),int(b['height'])
        check(png[:8] == b'\x89PNG\r\n\x1a\n' and png[12:16] == b'IHDR'
              and struct.unpack('>II',png[16:24]) in ((w,h),(2*w,2*h)), f'第 {index} 张预览应为原尺寸或二倍图。')
        name = escape(b['name'])
        cards.append(f'<figure><figcaption><b>{index:02d}</b><strong>{name}</strong><small>{w} × {h}</small></figcaption>'
                     f'<img src="data:image/png;base64,{base64.b64encode(png).decode()}" alt="{name}" width="{w}" height="{h}" draggable="false"></figure>')
    tpl = Path(__file__).with_name('copy_page.tpl').read_text(encoding='utf8')
    values = {'TITLE':escape(title), 'COUNT':str(len(boards)), 'CARDS':''.join(cards),
              'DATA':base64.b64encode(payload).decode(), 'SIZE':str(len(payload))}
    result = re.sub(r'@@([A-Z]+)@@',lambda m:values[m[1]],tpl)
    # Verify the exact encoded payload used by the click handler before writing.
    back = base64.b64decode(re.search(r'id="batch">([A-Za-z0-9+/=]+)<',result)[1],validate=True)
    check(back==payload, '复制页内嵌数据不一致。')
    checked_batch(back,expected,fonts)
    with output.open('x',encoding='utf8') as f:
        f.write(result)
    return dict(boards=boards,source=digest(original),payload=digest(payload),page=digest(output.read_bytes()),
                status='已核对复制页内嵌数据，Figma 实贴待验')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--title',required=True)
    p.add_argument('--board',action='append',required=True,nargs=3,metavar=('NAME','WIDTH','HEIGHT'))
    p.add_argument('--font',action='append',default=['PingFang SC'],help='仅已明确确认的额外字体')
    p.add_argument('--align-text',action='store_true',help='允许单行独占文字宽度对齐其已取整父框，增量小于 1 px')
    a = p.parse_args()
    try:
        print(json.dumps(build(a.folder,a.output,a.title,a.board,a.font,a.align_text),ensure_ascii=False,indent=2))
    except (OSError, ValueError, AttributeError, IndexError, KeyError, TypeError, OverflowError, ElementTree.ParseError,struct.error) as exc:
        sys.exit(f'未生成复制页。请核实批次、资源和格式。{str(exc)[:160]}')


if __name__=='__main__':
    main()
