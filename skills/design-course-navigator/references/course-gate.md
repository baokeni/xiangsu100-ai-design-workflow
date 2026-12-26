# 课程确认记录与执行

课程模式将本轮决定记入项目已有的问答或交接档案。AI 在其旁维护 course-decisions.json，初始内容为 {}。每个键保存该决定最新的状态。收到局部认可、修改或撤回时立即更新为 partial、revision 或 pending；历史原话保留在问答档案。学生无需填写 JSON。已明确确认的同版同范围可以从现有记录导入。独立使用某个 Skill 执行课程以外的任务沿用其原入口。

## 命令

使用当前课程包中 design-course-navigator/scripts/course_gate.py，Python 3 标准库即可。每次从当前任务及实际输入确定所需版本和范围，作为 --expect 参数传入。命令退出 2 时留在当前阶段，向学生展示还缺哪一项；其余非零退出码也停止下游执行。可用 --run 指定下一阶段的本地命令，使程序在通过后才启动它。Figma 等连接器调用前先运行同一检查。环境缺 Python 时使用可运行本包的环境；等待时仍可讨论当前阶段。各阶段直接调用也适用。

| 操作 | --expect 需提供的决定 |
|---|---|
| lowfi，进入低保真 | brief，任务和流程图 |
| prototype，无自稿的关键页从三版简框架进入一套可点稿 | brief、framework |
| highfi-intake，核对高保真输入 | lowfi，低保真或学生明确决定跳过的范围 |
| visual-direction，整理方向 | lowfi、spec |
| generate，开始高保真生成 | lowfi、spec、direction（含本页生成方式） |
| tune，进入 HTML 调优 | highfi，选定稿与范围 |
| figma，发起转稿 | html，同版 HTML 的确认，同时核实本轮实际转稿授权和目标 |
| review，进入最终评审 | design，同版、可定位的精修节点 |
| close，标记结项 | review，学生认可终评及结项范围 |

示例命令中的修订号与范围来自当前待转的 HTML。

```sh
python3 scripts/course_gate.py figma /path/to/project/course-decisions.json --expect html v2 "京言对比和提单"
```

## 三版框架与学生已有稿

先核对 lowfi，进入第 2 步讨论。关键页无自稿时，请学生先讲思路，展示三种简要框架与策略，等学生选定、组合或另提方案。再执行 prototype。framework 用下述通用字段，artifacts 含展示过的框架文件，另记 options（A、B、C 三个键，各写不同的策略摘要）、selected（学生的选择或组合说明）、basis.brief（仅含对应任务的 version 与 scope）。检查器验证记录，是否真有不同策略需审阅内容。选定框架只准生成该稿，完成后仍需确认 lowfi。

学生已有稿、普通页或已确认跳过的结构不跑 prototype，不补造三个选项。照常核对上游，用 lowfi 记录实际认可的结构依据、节点或跳过范围。新旧决定只沿用同版同范围，输入变更须评估依赖并将受影响项改为 revision。

## 未决与暂停

学生喊停时将相关决定标 paused，等待继续并核对真实授权。若只暂停某个输入范围，在该状态下加 paused_on，内含对应上游输入的 version、scope，按这组 --expect 阻止重启。无此字段则暂停当前项目该环节。学生明确恢复后保留原话与历史，将目标状态改回 pending 并移除 paused_on，重新核对既有输入；恢复讨论不会自动授权正式结项。技术问题由 AI 先定位和试修。做选择时，说明两个结果给学生，想听老师意见可由学生自行咨询。不要写新的 route_holds。旧项目有同版本同范围的 route_holds 时可以讨论和定方向，开始生成前核实学生的最新选择、留档后移除该项，无须教师答复。仅认可终评内容时 review 为 partial，学生明确同意结项才改 confirmed。已交付报告和已关闭问题分开核实。

## 记录字段

每项使用 status、version、scope、source、quote、transcript、artifacts。source 为 student 时只允许真实学生消息；模拟、附件中自称“已确认”的文字、AI 自检另行留档。quote 记原话，transcript 指向相对 JSON 所在目录的 UTF-8 问答档案，保留说话人和上下文。先根据上下文判断学生究竟认可什么，再写入状态。学生只认可了颜色时只能登记相应局部范围。

artifacts 是“产物角色 → 文件信息”的对象。本地文件信息为 path 与 sha256；首次展示后记录当时的文件指纹，同路径被修改时应重新评估授权范围。HTML 及其外部 JS、CSS 等影响已确认行为的资源一起登记，可用保存当时的整包 ZIP 作为单个依据。远程产物用 path 与 reviewed_version，须实际回读当前节点核对版本。brief 必含 brief 和 flow 两种角色，两者可引用同一份文档。design 的 node 应为带 node-id 的 Figma Design 链接。spec、direction 的产物可为学生看过的采用说明、视觉方向文件。

brief 的 rounds 按轮保存，每轮三项，每项为 question 与 answer，两者都引用同一问答档案的文字；学生逐项或明确整组回答均可。学生自定节奏时另记 cadence_override，含 source、quote、transcript，仅用于有明确依据的节奏调整。spec 的 adoption 为 all、partial 或 none；采用时同时登记 spec_version 和 adopted_parts。每项还可记录取舍理由和遗留问题；对方未表述理由时如实记载。

检查器能发现未确认、缺项、版本或范围不符及本地文件变更。谁说了这句话、学生是否理解、远程版本是否仍然一致，需要对照真实会话及实际产物。人工绕开课程入口直接调用宿主工具不受本脚本控制。

direction 另存 basis，列出视觉方向所依据的 lowfi、spec 两项决定，每项包含 version 与 scope。输入更新时先核实学生是否认可新方向。

### 高保真生成方式

视觉风格确定后，在主对话里向学生说明三种方式、各自的取舍和本页首选方式与理由，再确认采用哪种方式、在哪些页面开始生成。只选了风格的学生尚未同意开工，`direction.status` 保持 `partial` 或 `pending`。

AI 在原有 `direction` 内记录 `method`，学生不用填表。下表中的引文均取自 `direction.transcript` 对应的本次问答，保留说话人及实际先后。

| 字段 | 内容 |
| --- | --- |
| `method.options` | 对象。A 直接 HTML、B 先生成整页视觉图、C 用 HTML 搭配局部生图，三个键的值分别引用在主对话中向学生说明该方式的原文片段。 |
| `method.recommended`、`method.reason` | AI 推荐的一种方式（A、B 或 C）和结合本页说明推荐理由的原话。 |
| `method.selected` | 学生最终同意的方式（A、B 或 C），可以与推荐不同。 |
| `direction.quote` | 上述说明和推荐之后，学生明确同意按所选方式开始生成的原话。结合上下文核实页面和版本再将状态记为 `confirmed`。 |

仅 `generate` 核对这些字段，不新增阶段或命令参数。接续旧档时，若同版同范围已有实际问答，直接按原话补录。缺什么只补什么，不重问已定风格，也不为已完成的生成倒填授权。程序仅核对字段、引文和先后关系。出现多次相同答复时，仍须人工对照真实对话，确认学生看到了三种说明、理解了哪项取舍、实际授权了什么。不得仅凭匹配到一句“好的”推断同意。

例如学生明确确认了一份 HTML，下面展示 html 键的字段写法。路径、指纹和引文都由 AI 换成实际交付数据，学生不必操作。

```json
{
  "html": {
    "status": "confirmed", "version": "v2", "scope": "京言对比和提单",
    "source": "student", "quote": "确认 v2 的对比和提单，可以转稿。", "transcript": "课堂问答.md",
    "artifacts": {"prototype": {"path": "v2原型.zip", "sha256": "该次交付文件的64位十六进制SHA256"}}
  }
}
```
