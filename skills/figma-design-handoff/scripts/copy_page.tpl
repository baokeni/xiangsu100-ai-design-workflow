<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>@@TITLE@@ · 复制到 Figma</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#14251e;font:15px/1.55 "PingFang SC",system-ui,sans-serif;background:#f5f6f2}
main{max-width:1376px;padding:clamp(20px,4vw,56px);margin:auto}header{display:flex;align-items:center;justify-content:space-between;gap:24px;border-bottom:1px solid #d9dfd5;padding-bottom:26px}header>div{min-width:0}
.eyebrow,figcaption b{font:600 13px/1.5 ui-monospace,monospace;letter-spacing:.07em;color:#27644e}
h1{margin:10px 0;font-size:clamp(26px,3vw,40px);line-height:1.25;overflow-wrap:anywhere}p{margin:0;color:#53675f}.action{flex:none;max-width:100%}
button{display:flex;justify-content:center;align-items:center;gap:9px;min-height:52px;padding:12px 24px;background:#175642;color:white;border:0;border-radius:13px;cursor:pointer;line-height:1.5;font-family:inherit;font-size:16px;font-weight:600}
button:hover{background:#103e30}button:focus-visible{outline:3px solid #45a280;outline-offset:4px}button:disabled{opacity:.65;cursor:progress}button svg{width:21px;height:21px}
#notice{margin:15px 0 23px;font-size:14px;min-height:22px}#notice[data-state=ok]{color:#146448;font-weight:600}#notice[data-state=error]{color:#9e301b;font-weight:600}
section{display:flex;align-items:flex-start;flex-wrap:wrap;gap:clamp(20px,3vw,46px)}figure{width:100%;min-width:0;flex:1 1 248px;max-width:440px;margin:0 auto 20px}
figcaption{display:flex;gap:10px;align-items:center;line-height:1.4;margin:0 0 14px;overflow-wrap:anywhere}small{margin-left:auto;white-space:nowrap;color:#66716b;font-size:13px}
img{display:block;width:100%;height:auto;background:white;border-radius:16px;box-shadow:0 0 0 1px #14251e0c,0 8px 25px #152e2410}
@media(max-width:760px){header{display:block;padding-bottom:21px}.action{margin-top:20px}button{width:100%}}
</style>
</head>
<body>
<main>
<header>
<div><div class="eyebrow">FIGMA　/　@@COUNT@@ 个画板</div>
<h1>@@TITLE@@</h1>
<p>在电脑上点击复制，再到 Figma 空白处按 ⌘V 或 Ctrl+V。</p></div>
<div class="action"><button id="copy" type="button" aria-describedby="notice">
<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2.5"/><path d="M15 5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2"/></svg>
复制 @@COUNT@@ 个画板到 Figma</button></div>
</header>
<p role="status" aria-live="polite" id="notice">下方为预览图。请用上方按钮复制图层数据，原型跳转需要另行连接。</p>
<section aria-label="画板预览">@@CARDS@@</section>
</main>
<script type="application/octet-stream" id="batch">@@DATA@@</script>
<script>
const button=document.getElementById('copy'), notice=document.getElementById('notice');
function update(text,state){notice.textContent=text;notice.dataset.state=state}
button.addEventListener('click',async()=>{
  if(!window.isSecureContext || !navigator.clipboard?.write || !window.ClipboardItem){
    update('当前预览不支持复制。请下载 HTML 文件，用电脑上的 Chrome 打开。','error');return;
  }
  button.disabled=true;
  try{
    const source=atob(document.getElementById('batch').textContent);
    if(source.length!==@@SIZE@@){update('文件内容不完整。请重新获取复制页。','error');return}
    const blob=new Blob([source],{type:'text/html'});
    await navigator.clipboard.write([new ClipboardItem({'text/html':blob})]);
    update('已写入剪贴板。请粘贴到 Figma 空白处，核对 @@COUNT@@ 个画板的图层和字体。','ok');
  }catch(e){update('未能写入剪贴板。请允许页面复制后重试，或用桌面版 Chrome 打开。','error')}
  finally{button.disabled=false}
});
</script>
</body>
</html>
