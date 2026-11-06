# 采用图片与最终 HTML 的逐位置核对

这项检查回答：**当前交付 HTML 的指定位置，实际显示的是否是已冻结采用版的图片字节**。仅生成文件、改文件名、把新图放进素材清单、保留隐藏占位，都不能替代接入证据。内联 SVG、CSS 原生圆底和图形不强制登记为独立图片。

## 1. 在接入前冻结采用版

先记录采用文件的 SHA-256，再修改 HTML。不能在发现文件漂移后静默更新 SHA 来让检查变绿。每个采用版可以登记多个实际使用位置；离线版与在线/本地原版分别以各自的最终 HTML 和浏览器证据核对。

```json
{
  "schemaVersion": 1,
  "projectRoot": ".",
  "assets": [
    {
      "id": "hero-food",
      "path": "assets/hero-food.png",
      "sha256": "接入前冻结的64位SHA256",
      "uses": [
        {"selector": "#hero-food", "property": "src"},
        {"selector": ".detail-cover", "property": "background-image", "state": "detail-open"}
      ]
    }
  ]
}
```

- `projectRoot` 相对 manifest 所在目录，默认 `.`。manifest、HTML、runtime 和采用文件须位于该根内；符号链接解析后也不能越界。工具不读取网络文件。
- `path` 相对 `projectRoot`，是实际采用的本地图片文件。必须保留这份独立来源，即使交付 HTML 已将图片改为 data URI。
- `uses[].selector` 使用 CSS 选择器，`property` 支持 `src` 与 `background-image`。`expectedMatches` 默认 1，多处复用时明确填写正整数，所有匹配位置都需核对。
- `src` 核对浏览器的 `currentSrc`，涵盖 `srcset`/`picture` 实际选择，不能只查 HTML 的 `src`。
- 背景按 computed `background-image` 中 URL 的顺序，`backgroundIndex` 默认 0。多层背景可指定其他非负索引。CSS `image-set()` 的实际候选无法可靠取证时保持未核实，不假定第一个 URL 已显示。
- `state` 可选。只有调用者实际打开该状态后以相同名称采集，才检查相应位置。状态名称本身不证明操作已经执行，需由调用者保留实际操作证据。

## 2. 从本次真实浏览器加载中采集

`scripts/collect-asset-usage.js` 导出 `collectAssetUsage`，所有 helper 都位于函数内，可直接传给 `page.evaluate`。脚本不会启动浏览器、访问网络或新建图片请求，也不依赖第三方 npm 包。

```javascript
const {collectAssetUsage} = require('./scripts/collect-asset-usage.js');
const runtime = await page.evaluate(collectAssetUsage, {
  manifest,                         // 已读取的 manifest 对象
  htmlSha256,                      // 缺主文档响应时仅作未核实的期望值
  manifestSha256,                  // manifest 文件原始字节的 SHA-256
  state: 'detail-open',            // 可省略；实际完成状态切换后填写
  responseFingerprints: [
    {
      url: documentResponseUrl,
      sha256: actualDocumentBodySha256,
      byteLength: actualDocumentBodyLength,
      bodySource: 'browser-response',
      loaded: true,
      resourceType: 'document'
    },
    {
      url: imageResponseUrl,
      sha256: actualImageBodySha256,
      byteLength: actualImageBodyLength,
      bodySource: 'browser-response',
      loaded: true,
      resourceType: 'image'
    }
  ]
});
```

调用者在导航前监听本次页面的实际响应，以该响应的 body 字节计算 SHA 和长度；等待相应响应收集完成、图片加载和必要交互稳定后再采集。只提供本次导航及其后状态请求的响应，不能混用上一页、历史缓存记录或其他会话的响应。服务端应直接返回所核对的 HTML 文件，避免转码或注入导致主响应字节与磁盘文件不一致。

主文档响应的 `url` 须与 `location.href` 一致（忽略 fragment），并标 `resourceType:'document'`。存在该实际响应时，collector 将主响应真实 SHA 写入 `htmlSha256`、置 `htmlBindingVerified:true`。仅传磁盘预期 SHA 不会成为已核实。图片响应按当前 URL 匹配；同 URL 出现多种不同内容指纹时不挑选有利结果，保持未核实。重定向、跨来源、无法取得 body、缓存事件未提供 body 或 URL 无法对应时，不用事后 `fetch` 或读取磁盘文件冒充实际加载。

data URI 直接解码真实字节并计算 SHA，支持 base64 和百分号编码；不使用 URL 字符串的 SHA。普通图片需要本次实际响应指纹；`img` 另外检查 `complete`、`naturalWidth`、`naturalHeight`。CSS 背景通过 computed URL 和该 URL 的真实响应指纹确定资源，不能证明解码后每个像素的艺术质量。不要把没有取到响应体的文件路径自行算 SHA 填成 `browser-response`。

collector 返回以下结构（省略部分诊断字段）：

```json
{
  "schemaVersion": 1,
  "evidenceKind": "browser",
  "collector": "collect-asset-usage/1",
  "htmlSha256": "本次主文档响应字节SHA",
  "htmlBindingVerified": true,
  "manifestSha256": "冻结manifest文件字节SHA",
  "documentUrl": "http://127.0.0.1:PORT/final.html",
  "state": null,
  "capturedAt": "ISO时间",
  "viewport": {"width": 393, "height": 852, "dpr": 1},
  "observations": [
    {
      "assetId": "hero-food", "useIndex": 0,
      "selector": "#hero-food", "property": "src", "state": null,
      "matchCount": 1, "collectionIssue": null,
      "targets": [
        {
          "src": "assets/hero-food.png",
          "currentSrc": "http://127.0.0.1:PORT/assets/hero-food.png",
          "visible": true, "visibilityReasons": [], "loaded": true,
          "box": {"x": 16, "y": 88, "width": 120, "height": 120},
          "resource": {
            "url": "http://127.0.0.1:PORT/assets/hero-food.png",
            "sha256": "实际响应字节SHA", "byteLength": 1234,
            "evidenceSource": "browser-response", "responseLoaded": true
          }
        }
      ]
    }
  ]
}
```

多状态可保存 `{"snapshots":[runtimeDefault,runtimeDetail]}`。每个 snapshot 必须来自相同 HTML 与 manifest；每项取对应状态的最后一次完整 observation，不拼接多次采集的元素来凑齐通过。未声明 `state` 的位置取最后一份可用 observation。单个 snapshot 中同一使用项重复观察记录会失败。

## 3. 核对与状态

```sh
python3 scripts/verify-assets.py PROJECT/assets-manifest.json PROJECT/final.html \
  --runtime PROJECT/asset-runtime.json --output PROJECT/asset-report.json
```

Python 可用 `importlib.util.spec_from_file_location` 导入，并调用 `verify(manifest_path, html_path, runtime_path=None) -> dict`。输出根字段包含 `status`、`passed`、`htmlSha256`、`manifestSha256`、`checks`、`issues` 与 `boundary`。CLI 退出码：通过 0、失败 1、仅静态或取证不完整 2。

- `passed`：只有冻结来源 SHA、同版 HTML/manifest 绑定、所有指定位置/状态、实际加载内容 SHA、可见显示框都完整匹配，才有 `status:'passed', passed:true`。
- `failed`：采用来源漂移、错图/旧图、文件仅改名而内容不符、匹配位置缺失/数量错误、旧 HTML 或不同 manifest 的 runtime 等确定错误。
- `static-only`：没有 runtime，或实际响应、主文档绑定、加载、可见性、状态等仍未核实。即使一部分位置已检查，也不能声称浏览器通过。单项 `checks` 可为 `passed/failed/unverified/not-checked`，结合 `issues` 定位。

隐藏属性、祖先 `display:none`、`visibility:hidden`、零透明度、空显示框、祖先滚动/溢出容器完全裁掉的位置等均保留为未核实。复杂 `clip-path`、旧式 `clip` 和 mask 的可见区域无法可靠判断时也保守保持未核实。记录 viewport 内外，但长页可见性不会因当前滚出视口就直接失败。工具不证明未被遮挡、未被局部裁切、图片内容美术保真、整个交互流程运行或用户验收。最终仍需正常查看与对照。

测试中的人工 runtime JSON、模拟 DOM 只验证采集与判定逻辑。必须将这些结果与真实浏览器加载测试分别报告；不得修改 `evidenceKind` 字符串后当作真实运行证据。
