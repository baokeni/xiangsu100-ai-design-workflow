'use strict';
const $ = s => document.querySelector(s);
const data = JSON.parse($('#record').textContent);
const {stages, decisions, files} = data;
const safe = s => String(s??'').replace(/[&<>"']/g, v=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[v]));
const num = n => String(n).padStart(2,'0');
const tabs = [...document.querySelectorAll('nav button')];
const main = $('#content');
const storageKey = 'design-journal.v2.'+data.projectId;
let notes = {}, timer, current, lastPage, saved = true;
try { const old=JSON.parse(localStorage.getItem(storageKey)||'{}'); if(old&&typeof old==='object')notes=old; } catch { saved=false; }
const noteHint = () => saved ? '仅存本浏览器，重要内容请导出。不影响原始确认。' : '本次内容仅在当前页，关闭前请导出。';
function toast(s){
  $('#toast').textContent=s; clearTimeout(timer);
  timer=setTimeout(()=>$('#toast').textContent='',3400);
}
function download(blob,name){
  const link = document.createElement('a');
  link.href=URL.createObjectURL(blob); link.download=name;
  document.body.append(link); link.click(); link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}
$('#export').onclick=()=>{
  const parts=stages.map((s,i)=>notes[i]?.trim()?('## '+num(i+1)+' '+s.title+'\n\n'+notes[i]):'').filter(Boolean);
  if(!parts.length)return toast('在任一步写下笔记后即可导出。');
  download(new Blob(['# '+data.title+' · 我的补充\n\n'+parts.join('\n\n')],{type:'text/markdown;charset=utf-8'}),'我的设计笔记.md');
};
const url = f => 'data:'+f.type+';base64,'+f.data;
const bytes = f => Uint8Array.from(atob(f.data),v=>v.charCodeAt(0));
const modal=$('dialog'), viewer=$('#viewer');
function openFile(key){
  const f=files[key]; if(!f?.data)return;
  current=f;
  $('#modalTitle').textContent=f.label;
  $('#zoom').hidden=!f.type.startsWith('image/');
  viewer.className=''; $('#zoom').textContent='放大'; viewer.replaceChildren();
  if(f.type==='text/html'){
    const frame=document.createElement('iframe');
    frame.setAttribute('sandbox','allow-scripts');
    frame.title=f.label;
    frame.srcdoc=new TextDecoder().decode(bytes(f));
    viewer.append(frame);
  } else if(f.type.startsWith('image/')){
    const img=new Image(); img.alt=f.label; img.src=url(f); viewer.append(img);
  } else if(f.type==='application/pdf'){
    return download(new Blob([bytes(f)],{type:f.type}), f.name);
  } else {
    const pre=document.createElement('pre');
    pre.textContent=new TextDecoder().decode(bytes(f)); viewer.append(pre);
  }
  modal.showModal();
}
$('#zoom').onclick=()=>{$('#zoom').textContent=viewer.classList.toggle('zoom')?'适应屏幕':'放大';};
$('#save').onclick=()=>download(new Blob([bytes(current)],{type:current.type}), current.name);
$('#close').onclick=()=>modal.close();
modal.onclose=()=>viewer.replaceChildren();
const box=(label,value)=>value?'<div class="row"><b>'+label+'</b><p>'+safe(value)+'</p></div>':'';
const status=s=>'<small class="state '+(s.status.includes('确认')&&!s.status.startsWith('待')?'ok':'')+'">'+safe([s.version,s.status].filter(Boolean).join(' · '))+'</small>';
function stageLink(i,view,caption){
  return '<a class="jump" href="#0/'+i+'/'+(view||stages[i].active)+'">'+safe(caption||'回看第 '+(i+1)+' 步')+' ↗</a>';
}
function attachments(keys){
  const pictures=[],buttons=[];
  for(const k of keys){
    const f=files[k],label=safe(f.label);
    if(f.error)buttons.push('<span class="warning">'+label+' · '+safe(f.error)+'</span>');
    else if(f.link)buttons.push('<a class="pill" target="_blank" rel="noopener noreferrer" href="'+safe(f.link)+'">'+label+' ↗</a>');
    else if(f.type.startsWith('image/'))pictures.push('<button class="picture" data-file="'+safe(k)+'"><img alt="'+label+'" src="'+url(f)+'"><span>'+label+' ⤢</span></button>');
    else buttons.push('<button class="pill" data-file="'+safe(k)+'">'+(f.type==='application/pdf'?'下载 ':'查看 ')+label+' ↗</button>');
  }
  return (pictures.length?'<div class="gallery '+(pictures.length===1?'single':'')+'">'+pictures.join('')+'</div>':'')+
         (buttons.length?'<div class="actions">'+buttons.join('')+'</div>':'');
}
function stagePage(i,ver){
  const s=stages[i],view=s.views[ver-1];
  const side=stages.map((t,j)=>'<a href="#0/'+j+'/'+t.active+'" '+(j===i?'aria-current="step"':'')+'><em>'+num(j+1)+'</em><div><b>'+safe(t.title)+'</b>'+status(t)+'</div></a>').join('');
  const versions=s.views.map((v,j)=>'<a href="#0/'+i+'/'+(j+1)+'" '+(j===ver-1?'aria-current="true"':'')+'>'+safe(v.label)+'</a>').join('');
  const links=decisions.map((d,j)=>d.trail.some(e=>e.step===i+1)?'<a class="issue" href="#1/'+j+'">'+safe(d.question)+' <span>→</span></a>':'').join('');
  return '<div class="layout"><aside>'+side+'</aside><div class="card stage"><div class="eyebrow">第 '+num(i+1)+' 步　'+safe(s.date)+'</div>'+
    '<div class="heading"><h2>'+safe(s.title)+'</h2>'+status(s)+'</div><p>'+safe(s.summary||s.skip||(!view?'暂时没有成果记录。':''))+'</p>'+
    (view?'<div class="versions">'+versions+'</div><h3>'+safe(view.title||view.label)+'</h3><p>'+safe(view.text)+'</p>'+attachments(view.files):'')+
    (s.quote?'<blockquote>“'+safe(s.quote)+'”<small>学生原话</small></blockquote>':'')+
    box('本步范围',s.scope)+box('学生判断',s.student)+box('AI 协助',s.ai)+box('老师建议',s.teacher)+box('检查与遗留',s.checks)+box('后续使用',s.later)+box('下一步',s.next)+
    (links?'<section class="related"><h3>相关设计决策</h3>'+links+'</section>':'')+
    '<section class="notes"><h3>我的补充</h3><label for="note">'+safe(s.prompt||'下次重做这一步，你会改变哪个决定？')+'</label><textarea id="note" rows="3" placeholder="补充你的理由，或记下需要纠正的地方。">'+safe(notes[i])+'</textarea><small id="hint">'+noteHint()+'</small></section>'+
    '<div class="between">'+(i?stageLink(i-1,null,'上一步'):'<span></span>')+(i<5?stageLink(i+1,null,'下一步'):'<a class="jump" href="#1/0">回看设计决策 →</a>')+'</div></div></div>';
}
function decisionPage(i){
  if(!decisions.length)return '<section class="card">还没有记录关键取舍。有决定后，在这里回看它的依据和后续影响。</section>';
  const d=decisions[i];
  const list=decisions.map((q,j)=>'<a href="#1/'+j+'" '+(i===j?'aria-current="step"':'')+'><em>'+num(j+1)+'</em><b>'+safe(q.question)+'</b></a>').join('');
  const trail=d.trail.map(e=>{
    const s=stages[e.step-1],view=s.views[e.view-1];
    return '<article class="point"><small>第 '+e.step+' 步 · '+safe(s.title)+'</small><h3>'+safe(e.title)+'</h3><p>'+safe(e.text)+'</p>'+stageLink(e.step-1,e.view,view?'查看 '+view.label:'查看本步')+'</article>';
  }).join('');
  return '<div class="layout decisions"><aside>'+list+'</aside><div class="card"><div class="eyebrow">决策 '+num(i+1)+'</div><h2>'+safe(d.question)+'</h2><p class="lead">'+safe(d.choice||'待决定')+'</p>'+box('依据',d.reason)+box('取舍',d.alternative)+box('参与者',d.owner)+box('来源',d.source)+'<div class="trail">'+trail+'</div></div></div>';
}
function reflection(page){
  return '<div class="cards">'+stages.map((s,i)=>'<article class="card"><div class="eyebrow">'+num(i+1)+' / 06</div><h2>'+safe(s.title)+'</h2>'+
    (page===2?(box('我的贡献',s.student)||'<p>暂无个人贡献记录。</p>')+box('当时原话',s.quote)+box('老师建议',s.teacher):
    (box('AI 参与',s.ai)||'<p>暂无协作记录。</p>')+box('实际检查',s.checks)+box('后续使用',s.later)+box('再做一次',s.prompt))+
    stageLink(i,null,'回到原稿与笔记')+'</article>').join('')+'</div>';
}
function render(){
  const [a,b,c]=location.hash.slice(1).split('/').map(Number);
  const page=tabs[a]?a:0;
  const i=(page===1?decisions[b]:stages[b])?b:0;
  const ver=stages[i]?.views[c-1]?c:stages[i]?.active;
  tabs.forEach((button,j)=>button.setAttribute('aria-pressed',String(j===page)));
  main.innerHTML=page===0?stagePage(i,ver):page===1?decisionPage(i):reflection(page);
  if($('#note'))$('#note').oninput=e=>{
    notes[i]=e.target.value;
    try{localStorage.setItem(storageKey,JSON.stringify(notes));saved=true;}catch{saved=false;}
    $('#hint').textContent=noteHint();
  };
  if(lastPage!==undefined){
    main.focus({preventScroll:true});
    if(lastPage===page||window.scrollY>100)main.scrollIntoView({block:'start'});
  }
  const active=$('aside [aria-current]');
  if(active&&active.parentElement.scrollWidth>active.parentElement.clientWidth)active.parentElement.scrollLeft=active.offsetLeft-active.parentElement.offsetLeft;
  lastPage=page;
}
document.title=data.title+' · 设计过程档案';
$('#title').textContent=data.title;
$('#intro').textContent=data.intro;
$('#scope').textContent=data.scope;
$('#stats').innerHTML=[[stages.reduce((n,s)=>n+s.views.length,0),'版本记录'],[decisions.length,'设计问题'],[Object.values(files).filter(x=>x.data).length,'内嵌原件']].map(([v,k])=>'<div><b>'+num(v)+'</b><small>'+k+'</small></div>').join('');
if(data.warnings.length)$('#warnings').innerHTML='<details class="warning"><summary>有 '+data.warnings.length+' 项材料待核对</summary>'+data.warnings.map(s=>'<p>'+safe(s)+'</p>').join('')+'</details>';
tabs.forEach((button,j)=>button.onclick=()=>{location.hash=j+'/0';});
main.addEventListener('click',e=>{const btn=e.target.closest('[data-file]');if(btn)openFile(btn.dataset.file);});
window.addEventListener('hashchange',render);
render();
