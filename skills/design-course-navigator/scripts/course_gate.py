"""Validate the evidence for one course transition before handing off work."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

# One record per decision. Version and scope come independently from the current task.
REQUIRED = {
    'lowfi': ('brief',),
    'highfi-intake': ('lowfi',),
    'visual-direction': ('lowfi', 'spec'),
    'generate': ('lowfi', 'spec', 'direction'),
    'tune': ('highfi',),
    'figma': ('html',),
    'review': ('design',),
    'close': ('review',),
}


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
    if kind == 'spec':
        require(row.get('adoption') in ('all', 'partial', 'none'), '缺少规范采用决定')
        if row['adoption'] != 'none':
            require(nonempty(row.get('spec_version')) and nonempty(row.get('adopted_parts')), '需要规范版本及实际采用范围')
    if kind == 'design':
        require('node' in artifacts, '缺少已审阅的 Figma 节点')
    for label, item in artifacts.items():
        require(isinstance(item, dict) and nonempty(item.get('path')), '产物缺少路径')
        ref = item['path']
        if ref.startswith('https://'):
            if kind == 'design' and label == 'node':
                parsed = urlsplit(ref)
                require(parsed.hostname in ('www.figma.com','figma.com') and parsed.path.startswith(('/design/','/file/')) and 'node-id=' in parsed.query, '需要指向 Design 节点')
            require(item.get('reviewed_version') == version, '远程产物缺少已回读的对应版本')
        else:
            require(kind != 'design' or label != 'node', 'Design 节点须可定位')
            require(digest(base / ref) == item.get('sha256'), '产物内容已变更，请复核认可范围')


def pending_route(ledger, version, scope):
    for item in ledger.get('route_holds', []):
        if (item['version'], item['scope']) != (version, scope):
            continue
        for key in ('page', 'task', 'routes', 'blocker'):
            value = item.get(key)
            require(nonempty(value) and len(value.splitlines()) == 1 and value == value.strip(),
                    '求助摘要字段应为单行文字')
        return (f"老师，我在做{item['page']}，用户要{item['task']}。\n"
                f"我在考虑{item['routes']}。\n"
                f"{item['blocker']}，请您帮我决定这页走哪条路径。")
    return None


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
    if args.operation in ('highfi-intake', 'visual-direction', 'generate'):
        summary = pending_route(ledger, *expected['lowfi'])
        if summary:
            print(summary)
            return 3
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
