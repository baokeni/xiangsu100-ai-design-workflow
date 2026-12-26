"""Validate the evidence for one course transition before handing off work."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

# One record per decision. Version and scope come independently from the current task.
REQUIRED = {
    'lowfi': ('brief',),
    'prototype': ('brief', 'framework'),
    'highfi-intake': ('lowfi',),
    'visual-direction': ('lowfi', 'spec'),
    'generate': ('lowfi', 'spec', 'direction'),
    'tune': ('highfi',),
    'figma': ('html',),
    'review': ('design',),
    'close': ('review',),
}


# A later call must not silently restart a paused step from its earlier approval.
TARGETS = {'lowfi':('framework','lowfi'), 'prototype':('lowfi',),
           'highfi-intake':('spec','direction','highfi'), 'visual-direction':('direction','highfi'),
           'generate':('highfi',), 'tune':('html',), 'figma':('design',), 'review':('review',)}


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def quoted(base, record):
    require(record.get('source') == 'student', '需要真实学生的确认来源')
    quote = record.get('quote')
    require(nonempty(quote) and nonempty(record.get('transcript')), '缺少原话或问答记录路径')
    transcript = (base / record['transcript']).read_text(encoding='utf-8')
    require(quote.strip() in transcript, '在关联记录中找不到确认原话')
    return transcript


def validate_method(row, transcript):
    method = row.get('method')
    require(isinstance(method, dict), '缺少生成方式记录，请核对是否已说明三种方式并取得学生确认')
    options = method.get('options')
    routes = ('A', 'B', 'C')
    require(isinstance(options, dict) and set(options) == set(routes)
            and all(nonempty(v) for v in options.values()),
            '需记录在主对话中向学生说明的 A、B、C 三种生成方式')
    excerpts = {v.strip() for v in options.values()}
    require(len(excerpts) == 3, '三种方式需分别引用对应的说明')
    require(method.get('recommended') in routes and nonempty(method.get('reason')),
            '缺少明确推荐的生成方式或本页推荐理由')
    require(method.get('selected') in routes, '缺少学生最终采用的生成方式')
    # Earlier turns may contain identical short replies. Check whether a later
    # occurrence exists, leaving speaker and meaning to the conversation review.
    before = transcript[:transcript.rindex(row['quote'].strip())]
    require(all(text in before for text in excerpts) and method['reason'].strip() in before,
            '请核对问答档案，学生同意生成的原话须在三种方式说明和推荐理由之后')


def validate(base, kind, row, version, scope):
    require(isinstance(row, dict), '缺少决定记录')
    require(row.get('status') == 'confirmed', '仍待确认或待修改')
    require(row.get('version') == version and row.get('scope') == scope, '版本或认可范围不同')
    transcript = quoted(base, row)
    artifacts = row.get('artifacts')
    require(isinstance(artifacts, dict) and artifacts, '缺少当时展示的产物或决定说明')
    if kind == 'brief':
        require({'brief', 'flow'} <= artifacts.keys(), '需要同时展示任务说明和流程图')
        if 'cadence_override' in row:
            quoted(base, row['cadence_override'])
        else:
            rounds = row.get('rounds', [])
            require(isinstance(rounds, list) and 3 <= len(rounds) <= 4, '需要三至四轮已答澄清或学生明确调整节奏')
            for questions in rounds:
                require(isinstance(questions, list) and len(questions) == 3, '每轮需要三道已答问题')
                for item in questions:
                    require(isinstance(item, dict) and all(nonempty(item.get(k)) and item[k] in transcript for k in ('question', 'answer')), '问答缺失或与留档不符')
    if kind == 'framework':
        options = row.get('options')
        require(isinstance(options, dict) and set(options) == set('ABC')
                and all(nonempty(x) for x in options.values())
                and len(set(x.strip() for x in options.values())) == 3,
                '先用三个不同策略展示关键页框架')
        require(nonempty(row.get('selected')), '请学生选定、组合或提出自己的框架')
    if kind == 'spec':
        require(row.get('adoption') in ('all', 'partial', 'none'), '缺少规范采用决定')
        if row['adoption'] != 'none':
            require(nonempty(row.get('spec_version')) and nonempty(row.get('adopted_parts')), '需要规范版本及实际采用范围')
    if kind == 'direction':
        validate_method(row, transcript)
    if kind == 'design':
        require('node' in artifacts, '缺少已审阅的 Figma 节点')
    for label, item in artifacts.items():
        require(isinstance(item, dict) and nonempty(item.get('path')), '产物缺少路径')
        ref = item['path']
        if ref.startswith('https://'):
            if kind == 'design' and label == 'node':
                parsed = urlsplit(ref)
                require(parsed.hostname in ('www.figma.com','figma.com') and parsed.path.startswith(('/design/','/file/')) and re.search(r'(?:^|&)node-id=\d+(?:-|:|%3[Aa])\d+(?:&|$)',parsed.query), '需要指向 Design 节点')
            require(item.get('reviewed_version') == version, '远程产物缺少已回读的对应版本')
        else:
            require(kind != 'design' or label != 'node', 'Design 节点须可定位')
            require(digest(base / ref) == item.get('sha256'), '产物内容已变更，请复核认可范围')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=REQUIRED)
    parser.add_argument('ledger', type=Path)
    parser.add_argument('--expect', nargs=3, metavar=('DECISION','VERSION','SCOPE'), action='append', required=True)
    parser.add_argument('--run', nargs=argparse.REMAINDER, help='核对通过后执行的本地下一步命令')
    args = parser.parse_args()
    expected = {name: (version, scope) for name, version, scope in args.expect}
    require(set(expected) == set(REQUIRED[args.operation]) and len(expected)==len(args.expect),
            '本次操作需核对 '+', '.join(REQUIRED[args.operation]))
    require(all(nonempty(v) and nonempty(s) for v, s in expected.values()), '请输入实际版本和认可范围')
    ledger = json.loads(args.ledger.read_text(encoding='utf-8'))
    require(isinstance(ledger, dict), '决定记录应为对象')
    for target in TARGETS.get(args.operation, ()):
        row = ledger.get(target) or {}
        if row.get('status') == 'paused':
            context = row.get('paused_on')
            if context is not None:
                require(isinstance(context,dict) and nonempty(context.get('scope')) and nonempty(context.get('version')),
                        '暂停依据应含输入版本和范围')
                if (context['version'],context['scope']) not in expected.values():
                    continue
            require(False, '该阶段已暂停。请核对学生明确恢复的范围，再更新对应状态。')
    if args.operation == 'generate':
        for item in ledger.get('route_holds', []):
            if (item['version'], item['scope']) == expected['lowfi']:
                require(False, '旧记录中有未决选项。核实学生当前选择、更新决定并清除对应旧项后继续。')
    if args.operation == 'prototype':
        version, scope = expected['brief']
        require(isinstance(ledger.get('framework'),dict) and
                ledger['framework'].get('basis',{}).get('brief') == {'version':version,'scope':scope},
                '请复核框架采用的任务说明与流程图版本和范围')
    for name, (version, scope) in expected.items():
        try:
            validate(args.ledger.parent, name, ledger.get(name), version, scope)
        except (ValueError, OSError) as error:
            raise ValueError(f'{name}：{error}') from error
    if args.operation == 'generate':
        basis = ledger['direction'].get('basis', {})
        for name in ('lowfi','spec'):
            version, scope = expected[name]
            require(basis.get(name) == {'version': version, 'scope': scope}, '方向所依据的低保真或规范采用决定已变更')
    print('通过 · '+args.operation, flush=True)
    return subprocess.run(args.run, check=False).returncode if args.run else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as error:
        print('暂停 · '+str(error), file=sys.stderr)
        sys.exit(2)
