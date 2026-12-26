"""Build an offline project journal from explicitly listed evidence."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit, parse_qsl
import uuid

ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'archive'
LABELS = ('先讲清需求','低保真探索','高保真生成','人工调优与 HTML 确认','Figma 转稿与精修','最终校验')
KEYS = ('brief','lowfi','highfi','html','design','review')
STATES = {'pending':'待确认','paused':'已暂停','confirmed':'已确认','revision':'修改中','partial':'局部认可'}
TYPES = {'.html':'text/html','.png':'image/png','.svg':'image/svg+xml','.jpg':'image/jpeg',
         '.jpeg':'image/jpeg','.webp':'image/webp','.gif':'image/gif','.pdf':'application/pdf',
         '.md':'text/markdown','.txt':'text/plain'}
OUTPUT = '设计过程档案.html'
MARKER = '<!-- design-course-journal v2 -->'


def require(value, message):
    if not value:
        raise ValueError(message)


def init(root, title):
    root.mkdir(exist_ok=True, parents=True)
    draft = {'projectId':uuid.uuid4().hex,'title':title,'intro':'','scope':'',
             'stages':[{'title':step,'views':[]} for step in LABELS], 'decisions':[], 'files':{}}
    with (root/'design-process.json').open('x',encoding='utf-8') as f:
        json.dump(draft, f, ensure_ascii=False, indent=2)
    print('已创建 design-process.json，原项目与确认记录未变。')


def clean(obj, fields):
    require(isinstance(obj,dict),'条目应为对象')
    result = {}
    for key in fields.split():
        value = obj.get(key,'')
        require(isinstance(value,str),key+' 应为文字')
        if value.strip():
            result[key] = value.strip()
    return result


def records(parent, key):
    result = parent.get(key,[])
    require(isinstance(result,list),key+' 应为列表')
    return result


def asset(root, entry, warnings):
    info = clean(entry,'label')
    path = entry['path']
    require(isinstance(path,str) and path.strip() and 'label' in info,'请提供条目名 label 和路径 path')
    if path.startswith('https://'):
        u = urlsplit(path)
        require(u.hostname and not u.username and not u.password and not re.search(r'[\x00-\x20\\]',path)
                and not any(re.search('token|secret|signature|password|^key$|^t$',k,re.I) for k,_ in parse_qsl(u.query)),
                '请使用不含令牌、会话或凭据的 HTTPS 链接')
        return dict(info,link=path)
    parts = Path(path).parts
    require(not Path(path).is_absolute() and parts and not any(x.startswith('.') for x in parts)
            and '\\' not in path and ':' not in path,'请仅引用项目内相对路径')
    file = root/path
    require(not any((root/Path(*parts[:i])).is_symlink() for i in range(1,len(parts)+1)),
            '档案不能收录软链接')
    require(not {'clarifications','问答记录','项目过程与交接.md',OUTPUT}.intersection(parts),
            '请勿嵌入问答原文、交接底稿或档案自身')
    mime = TYPES.get(file.suffix.lower())
    require(mime,'不支持该文件类型，请用截图或自含 HTML')
    if not file.is_file():
        warnings.append(info['label']+' · 文件缺失')
        return dict(info,error='缺少文件')
    data = file.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if not data or (entry.get('sha256') and digest != entry['sha256']):
        warnings.append(info['label']+' · 文件为空或版本已变')
        return dict(info,error='请复核版本')
    if mime=='text/html':
        page = data.decode('utf-8-sig')
        require(MARKER not in page[:200], '不能套入另一份档案')
        if re.search(r'''(?i)<(?:img|script|link|video|source|iframe)\b[^>]*?\s(?:src|href)\s*=\s*["'](?!data:|#|about:|blob:)''',page):
            warnings.append(info['label']+' · 有外部资源，请检查离线预览')
    return dict(info,name=file.name,type=mime,sha256=digest,data=base64.b64encode(data).decode('ascii'))


def prepare(root):
    source = json.loads((root/'design-process.json').read_text(encoding='utf-8'))
    data = clean(source,'title intro scope projectId')
    require(data.get('title') and data.get('projectId'),'缺少 title 或稳定 projectId')
    ledger = root/'course-decisions.json'
    ledger = json.loads(ledger.read_text(encoding='utf-8')) if ledger.is_file() else {}
    require(isinstance(ledger,dict),'确认记录应为对象')
    stages, decisions, files, warnings = [], [], {}, []
    entries = source.get('files',{})
    require(isinstance(entries,dict),'files 应按编号列出')
    rows = records(source,'stages')
    require(len(rows)==6,'保留六步，未做的步骤可用空对象占位')
    for idx, row in enumerate(rows):
        stage = clean(row,'title date summary student ai teacher later prompt quote skip checks next')
        stage.setdefault('title',LABELS[idx])
        decision = ledger.get(KEYS[idx],{})
        if decision:
            status = decision.get('status','pending')
            stage['status'] = STATES.get(status,'待核对')
            stage.update(clean(decision,'version scope'))
            if status=='confirmed':
                if decision.get('source')!='student' or not all(decision.get(x) for x in ('version','scope','quote','artifacts','transcript')):
                    warnings.append(stage['title']+' · 确认记录不全')
                    stage['status'] = '待核对'
                elif idx==5:
                    stage['status']='结项已确认'
            if stage.get('skip') and stage['status']=='已确认':
                stage['status']='已确认跳过'
        elif stage.get('skip'):
            stage['status']='拟跳过'
        views = []
        for view in records(row,'views'):
            item = clean(view,'label title text')
            require(item.get('label'),'每一版至少提供 label')
            item['files'] = records(view,'files')
            for key in item['files']:
                require(isinstance(key,str) and key in entries,'缺少文件编号 '+str(key))
                if key not in files:
                    files[key] = asset(root,entries[key],warnings)
            views.append(item)
        stage.setdefault('status','记录中' if views or len(stage)>1 else '未开始')
        stage['views'] = views
        active = row.get('active',len(views) or 1)
        require(isinstance(active,int) and 1<=active<=max(1,len(views)),'默认预览序号超出范围')
        stage['active'] = active
        stages.append(stage)
    for original in records(source,'decisions'):
        item = clean(original,'question choice reason alternative owner source')
        require(item.get('question'),'每个取舍需标明具体问题')
        item['trail']=[]
        for event in records(original,'trail'):
            point=clean(event,'title text')
            step = event.get('step')
            require(isinstance(step,int) and 1<=step<=6,'步骤应在 1 到 6 之间')
            view=event.get('view')
            if view is not None:
                require(isinstance(view,int) and 1<=view<=len(stages[step-1]['views']),'所指版本不存在')
                point['view']=view
            item['trail'].append(dict(point,step=step))
        decisions.append(item)
    return dict(data,stages=stages,decisions=decisions,files=files,warnings=warnings)


def build(root):
    output=root/OUTPUT
    require(not output.is_symlink(),'请先核实同名链接')
    if output.exists():
        with output.open('rb') as prior:
            require(MARKER.encode() in prior.read(200),'已有同名手工档案，请保留原件后再生成')
    data=prepare(root)
    page=(ASSETS/'index.html').read_text(encoding='utf-8')
    for key,filename in (('STYLE','style.css'),('APP','app.js')):
        page=page.replace('@@'+key+'@@',(ASSETS/filename).read_text(encoding='utf-8'))
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    page=page.replace('@@DATA@@',payload)
    with NamedTemporaryFile('w',dir=root,encoding='utf-8',delete=False) as temp:
        temp.write(page)
    os.replace(temp.name,output)
    for warning in data['warnings']:
        print('待核对 · '+warning,file=sys.stderr)
    print(f"{output} · {len(data['decisions'])} 个问题 · {len(data['files'])} 个文件或链接 · {len(data['warnings'])} 项提示")


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project',type=Path)
    cli.add_argument('--init',metavar='项目名',help='只初始化项目展示记录，已有文件不覆盖')
    args=cli.parse_args()
    try:
        if args.init is not None:
            require(args.init.strip(),'请提供项目名')
            init(args.project,args.init)
        else:
            build(args.project)
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e:
        sys.exit('档案未更新 · '+str(e))
