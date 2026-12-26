'use strict';
/* Optional isolated capture for a trusted, self-contained static conversion copy.
   No SDK is bundled. Use only a currently authorized Figma capture script. */
const fs = require('node:fs'), path = require('node:path');
const {pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');
const hash = value => createHash('sha256').update(value).digest('hex');

async function run() {
  if (process.argv.length !== 5) throw Error('用法：node capture_copy.cjs 静态副本.html 已核实的官方捕获脚本.js 新目录');
  const [file, sdk, out] = process.argv.slice(2).map(x => path.resolve(x));
  const html = fs.readFileSync(file, 'utf8'), script = fs.readFileSync(sdk, 'utf8');
  if (fs.existsSync(out)) throw Error('捕获目录已存在。请选择新目录。');
  if (/<(?:script|iframe|object|embed|base)\b|\son[a-z]+\s*=|<meta\b[^>]*http-equiv/i.test(html))
    throw Error('请使用不含脚本、嵌套网页、事件处理器和跳转的静态副本。');
  const {chromium} = require(require.resolve('playwright', {paths:[process.cwd(),__dirname]}));
  const browser = await chromium.launch({
    channel:'chrome', headless:true, chromiumSandbox:true,
    args:['--disable-background-networking','--no-first-run']
  });
  try {
    const ctx = await browser.newContext({offline:true,deviceScaleFactor:1,locale:'zh-CN',serviceWorkers:'block'});
    const page = await ctx.newPage(), url = pathToFileURL(file).href;
    const errors = [];
    page.on('pageerror', e => errors.push(e.message.slice(0,160)));
    await page.route('**/*', r => {
      if (r.request().url() === url) return r.continue();
      errors.push('存在非内嵌资源，请改为自包含副本。');
      return r.abort();
    });
    await page.goto(url);
    const box = await page.locator('#strip').boundingBox({timeout:4000});
    if (!box || !Number.isInteger(box.width) || !Number.isInteger(box.height))
      throw Error('#strip 须为整数原尺寸。');
    await page.setViewportSize({width:box.width,height:box.height});
    const boards = await page.evaluate(async () => {
      if (!window.isSecureContext || !window.ClipboardItem) throw Error('环境不支持 ClipboardItem。');
      await document.fonts.ready;
      await Promise.all([...document.images].map(img => img.decode()));
      const root = document.querySelector('#strip'), b = root.getBoundingClientRect();
      if (b.x || b.y || b.width !== innerWidth || b.height !== innerHeight)
        throw Error('把 #strip 固定在原点并给出原始总宽高。');
      return [...root.children].map(node => {
        const {x,y,width,height} = node.getBoundingClientRect();
        const name = node.getAttribute('aria-label');
        if (!name || ![x,y,width,height].every(Number.isInteger)) throw Error('各画板需 aria-label 和整数外框。');
        return {name,x,y,width,height};
      });
    });
    if (!boards.length) throw Error('在 #strip 内放入至少一个已确认画板。');
    const images = [];
    for (const {x,y,width,height} of boards)
      images.push(await page.screenshot({clip:{x,y,width,height}}));
    // A synthetic sink on this isolated page only. Never access the OS clipboard.
    await page.evaluate(() => {
      Object.defineProperty(navigator,'clipboard',{value:{write: async items => {
        if (items.length !== 1) throw Error('需一个完整捕获。');
        window.__batch = await (await items[0].getType('text/html')).text();
      }}});
    });
    await page.addScriptTag({content:script});
    await page.evaluate(() => {
      if (!window.figma?.captureForDesign) throw Error('当前脚本不支持复制捕获。');
      Promise.resolve(window.figma.captureForDesign({selector:'#strip'}))
        .then(() => {window.__finished=true;}, () => {window.__finished=true;});
    });
    await page.waitForFunction(()=>window.__batch || window.__finished, null, {timeout:20000});
    const clip = await page.evaluate(()=>window.__batch);
    if (errors.length) throw Error(errors[0]);
    if (!clip || !clip.includes('<!--(figh2d)')) throw Error('缺少本次 h2d 复制内容，检查 SDK 能力。');
    fs.mkdirSync(out);
    images.forEach((data,i)=>fs.writeFileSync(path.join(out,String(i+1).padStart(2,'0')+'.png'),data,{flag:'wx'}));
    fs.writeFileSync(path.join(out,'capture.txt'),clip,{flag:'wx'});
    console.log(JSON.stringify({boards,source:hash(html),sdk:hash(script),capture:hash(clip)},null,2));
  } finally { await browser.close(); }
}
run().catch(e=>{ console.error(e.message.slice(0,350)); process.exitCode=1; });
