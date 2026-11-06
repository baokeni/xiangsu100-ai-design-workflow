#!/usr/bin/env python3
"""Build one offline comparison file; do not capture, resize or edit images."""
import argparse
import base64
import hashlib
import html
from html.parser import HTMLParser
import importlib.util
import json
import math
import mimetypes
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from PIL import Image


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def esc(value):
    return html.escape(str(value), quote=True)


class ResourceAudit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.failures = []

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        keys = ['src', 'poster', 'data'] if tag in ('img', 'script', 'iframe', 'audio', 'video', 'source', 'embed', 'object') else []
        if tag == 'link':
            keys.append('href')
        for key in keys:
            value = data.get(key, '')
            if value and not value.startswith(('data:', '#')):
                self.failures.append(f'{tag}.{key}: {value}')
        if data.get('srcset'):
            self.failures.append('Flatten srcset resources before packaging')
        if tag == 'iframe' and data.get('srcdoc'):
            nested = ResourceAudit()
            nested.feed(data['srcdoc'])
            self.failures.extend(nested.failures)


def image_size(path):
    if path.suffix.lower() == '.svg':
        root = ET.fromstring(path.read_bytes())
        box = root.get('viewBox', '').split()
        if len(box) == 4:
            size = [float(box[2]), float(box[3])]
        else:
            size = [float(root.get(k, '').removesuffix('px')) for k in ('width', 'height')]
        if any(not math.isfinite(v) or v <= 0 for v in size):
            raise ValueError('Invalid SVG dimensions: '+str(path))
        return size
    with Image.open(path) as image:
        return list(image.size)


def build(config_path, output_path):
    config_path = Path(config_path).resolve()
    output_path = Path(output_path).resolve()
    cfg = json.loads(config_path.read_text(encoding='utf-8'))
    if output_path == config_path:
        raise ValueError('Output would overwrite the input config')
    inputs = {}

    def local(value):
        if not isinstance(value, str) or not value or re.match(r'^[a-zA-Z]+://', value):
            raise ValueError('A local file path is required')
        path = (config_path.parent / value).resolve()
        if not path.is_file():
            raise ValueError('Missing input: '+str(path))
        if path == output_path:
            raise ValueError('Output would overwrite an input')
        inputs[str(path)] = digest(path)
        return path

    def uri(path):
        mime = mimetypes.guess_type(path.name)[0] or ''
        if not mime.startswith('image/'):
            raise ValueError('Unsupported image file: '+str(path))
        return 'data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')

    reference = local(cfg['reference'])
    if reference.suffix.lower() != '.png':
        raise ValueError('Reference must be the frozen PNG for this contract')
    canvas = image_size(reference)
    replica = local(cfg['replica'])
    source = replica.read_text(encoding='utf-8')
    audit = ResourceAudit()
    audit.feed(source)
    if re.search(r'@import\b', source, re.I):
        audit.failures.append('CSS import is not self-contained')
    for match in re.finditer(r'url\(\s*([\x22\x27]?)(.*?)\1\s*\)', source, re.I | re.S):
        if not match[2].strip().startswith(('data:', '#')):
            audit.failures.append('CSS url: '+match[2])
    if audit.failures:
        raise ValueError('Replica needs resource inlining: '+repr(audit.failures[:6]))
    asset_audit = None
    asset_audit_text = '图片接入尚未自动核对'
    if 'assetAudit' in cfg:
        audit_config = cfg['assetAudit']
        if not isinstance(audit_config, dict):
            raise ValueError('assetAudit must be an object with a local manifest path')
        adoption_manifest = local(audit_config.get('manifest'))
        runtime = local(audit_config['runtime']) if 'runtime' in audit_config else None
        verifier_path = Path(__file__).with_name('verify-assets.py')
        spec = importlib.util.spec_from_file_location('skill_asset_verifier', verifier_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        asset_audit = module.verify(adoption_manifest, replica, runtime)
        if asset_audit.get('status') != 'passed' or asset_audit.get('passed') is not True:
            reasons = []
            for item in asset_audit.get('issues', []):
                location = str(item.get('assetId', 'project'))
                if 'useIndex' in item:
                    location += ' use '+str(item['useIndex'])
                reasons.append(location+': '+str(item.get('code', 'unverified'))+': '+str(item.get('message', '')))
            if not reasons:
                reasons.append(json.dumps(asset_audit.get('checks', []), ensure_ascii=False))
            raise ValueError('Asset audit did not pass ('+str(asset_audit.get('status', 'unknown'))+'): '+'; '.join(reasons))
        adopted = json.loads(adoption_manifest.read_text(encoding='utf-8'))
        project_root = Path(asset_audit['projectRoot'])
        for asset in adopted['assets']:
            local(str(project_root / asset['path']))
        asset_audit_text = '采用图片已核对当前HTML'
    supplied_preview = cfg['preview']
    width, height = supplied_preview['width'], supplied_preview['height']
    content_height = supplied_preview.get('contentHeight', height)
    dpr = supplied_preview.get('deviceScaleFactor', 1)
    if any(type(v) is not int or v <= 0 for v in (width, height, content_height)):
        raise ValueError('Preview width, height and contentHeight must be positive integers')
    if type(dpr) not in (int, float) or not math.isfinite(dpr) or dpr <= 0:
        raise ValueError('Preview deviceScaleFactor must be a finite positive number')
    physical_size = [width * dpr, content_height * dpr]
    if any(not math.isfinite(v) for v in physical_size):
        raise ValueError('Preview deviceScaleFactor produces a non-finite screenshot canvas')
    expected_canvas = [round(v) for v in physical_size]
    if canvas != expected_canvas:
        raise ValueError('Frozen screenshot canvas does not match preview width/contentHeight and deviceScaleFactor: '
                         f'expected {expected_canvas}, got {canvas}; provide actual DPR explicitly')
    preview = {'width': width, 'height': height, 'contentHeight': content_height, 'deviceScaleFactor': dpr}
    versions = cfg['versions']
    ids = [v['id'] for v in versions]
    if not ids or len(set(ids)) != len(ids) or any(not re.fullmatch(r'[a-z0-9-]+', v) for v in ids):
        raise ValueError('Version ids must be unique lowercase identifiers')
    current_id = cfg['current']
    if current_id not in ids:
        raise ValueError('Current version is missing')
    current = next(v for v in versions if v['id'] == current_id)
    if current.get('htmlSha256') != digest(replica):
        raise ValueError('Current screenshot is not bound to this delivery HTML fingerprint')
    options, layers, version_paths = [], [], {}
    for version in versions:
        path = local(version['image'])
        if path.suffix.lower() != '.png' or image_size(path) != canvas:
            raise ValueError('Mixed screenshot canvases; do not resize candidates to fit')
        version_paths[version['id']] = path
        selected = ' selected' if version['id'] == current_id else ''
        options.append(f'<option value="{esc(version["id"])}"{selected}>{esc(version["label"])}</option>')
        layers.append(f'<img class="version" data-version="{esc(version["id"])}" src="{uri(path)}" alt="{esc(version["label"])}" hidden>')
    history = [version for version in versions if version['id'] != current_id]
    history_control = history_panel = ''
    if history:
        history_options = ''.join(f'<option value="{esc(v["id"])}">{esc(v["label"])}</option>' for v in history)
        history_control = ('<label id="history-control" hidden>历史版本'
                           '<select id="history-version" aria-label="并排历史版本">'+history_options+'</select></label>')
        history_panel = ('<figure class="comparison-panel" id="history-panel"><figcaption>历史 · '
                         '<span id="history-label">'+esc(history[0]['label'])+'</span></figcaption>'
                         '<img id="history-image" src="'+uri(version_paths[history[0]['id']])+'" alt="历史截图"></figure>')
    metric_text = '未提供冻结测量合同；本页只提供视觉对照，不宣称MAE达标。'
    result = None
    if cfg.get('measurement'):
        measurement = cfg['measurement']
        contract = local(measurement['contract'])
        spec = importlib.util.spec_from_file_location('skill_mae', Path(__file__).with_name('measure-ui-mae.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.measure(contract, measurement['contractSha256'], version_paths[current_id])
        if result['referenceSha256'] != digest(reference):
            raise ValueError('Viewer reference differs from the frozen measurement reference')
        valid = result['validPixels']
        metric_text = f'当前UI MAE：{result["uiMAE"]:.6f}；有效像素 {valid}，排除 {result["excludedPixels"]}。'
        if result['threshold'] is None:
            metric_text += '未约定阈值，不判定达标。'
        else:
            status = '达到' if result['meetsUIThreshold'] else '未达到'
            metric_text += f'{status}合同阈值 ≤ {result["threshold"]}。'
        metric_text += '数值不代表图片内容保真、参数规整、交互或逐像素1:1。'
    groups = {}
    asset_ids = set()
    for asset in cfg.get('assets', []):
        if not asset.get('source'):
            raise ValueError('Every adopted asset needs its source type')
        if not asset.get('id') or asset['id'] in asset_ids:
            raise ValueError('Asset ids must be nonempty and unique')
        asset_ids.add(asset['id'])
        path = local(asset['path'])
        size = image_size(path)
        dimensions = f'{size[0]:g} × {size[1]:g}'
        coords = ''
        if asset.get('sourceBox') is not None:
            box = asset['sourceBox']
            if len(box) != 4 or any(type(n) is not int for n in box) or not (0 <= box[0] < box[2] and 0 <= box[1] < box[3]):
                raise ValueError('Invalid source crop coordinates')
            coords = ' · 原图坐标 '+str(box)
        info = path.name+' · '+dimensions+' · '+str(asset['source'])+coords
        card = f'<article class="asset-card" data-info="{esc(info)}"><button type="button" class="asset-image" aria-label="放大：{esc(asset["label"])}"><img src="{uri(path)}" alt="{esc(asset["label"])}"></button><div class="asset-meta"><strong>{esc(asset["label"])}</strong><p>{esc(path.name)} · {esc(dimensions)}</p><p>{esc(asset["source"])}{esc(coords)}</p><a download="{esc(path.name)}">下载素材</a></div></article>'
        groups.setdefault(asset.get('group', '采用素材'), []).append(card)
    asset_html = ''.join(f'<h3>{esc(name)} · {len(cards)} 项</h3><div class="asset-row">'+''.join(cards)+'</div>' for name, cards in groups.items())
    template = (Path(__file__).resolve().parent.parent / 'assets/comparison.html').read_text(encoding='utf-8')
    mapping = {'TITLE': esc(cfg.get('title', '截图还原对照')), 'VIEW_WIDTH': str(width), 'VIEW_HEIGHT': str(height),
               'CONTENT_HEIGHT': str(content_height), 'DPR': str(dpr), 'CANVAS_WIDTH': str(canvas[0]),
               'CANVAS_HEIGHT': str(canvas[1]), 'OPTIONS': ''.join(options), 'REFERENCE': uri(reference),
               'VERSIONS': ''.join(layers), 'CURRENT_IMAGE': uri(version_paths[current_id]),
               'CURRENT_LABEL': esc(current['label']), 'HISTORY_CONTROL': history_control,
               'HISTORY_PANEL': history_panel,
               'HISTORY_NOTE': '可选择已有历史截图；各列使用同一截图画布和查看尺寸。' if history else '未提供历史截图；并排模式只显示冻结原图与当前截图。',
               'METRICS': esc(metric_text), 'REPLICA': esc(source), 'ASSETS': asset_html,
               'ASSET_AUDIT_TEXT': esc(asset_audit_text),
               'ASSET_AUDIT_STATUS': 'passed' if asset_audit else 'not-provided'}
    # Single substitution avoids interpreting token-like text inside user's HTML.
    output = re.sub(r'@@([A-Z_]+)@@', lambda m: mapping[m[1]], template)
    sidecar = output_path.with_name(output_path.name+'.manifest.json')
    if str(sidecar) in inputs or sidecar == config_path:
        raise ValueError('Manifest output would overwrite an input')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(output, encoding='utf-8')
    manifest = {'inputConfigSha256': digest(config_path), 'inputs': inputs, 'replicaSha256': digest(replica), 'currentSnapshotSha256': digest(version_paths[current_id]), 'outputSha256': digest(output_path), 'canvas': canvas, 'preview': preview, 'assetCount': len(asset_ids), 'versionIds': ids, 'historyVersionIds': [v['id'] for v in history], 'measurement': result, 'assetAudit': asset_audit, 'boundary': 'File assembly and fingerprint binding; assetAudit checks caller-supplied evidence separately from UI MAE, image fidelity, interaction and user acceptance.'}
    sidecar.write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = build(args.config, args.output)
    print(json.dumps({'output': str(Path(args.output).resolve()), 'assets': result['assetCount'], 'versions': result['versionIds']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
