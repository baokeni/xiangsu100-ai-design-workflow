# 课程确认记录与执行

课程模式将本轮决定记入项目已有的问答或交接档案。AI 在其旁维护 course-decisions.json，初始内容为 {}。每个键保存该决定最新的状态。收到局部认可、修改或撤回时立即更新为 partial、revision 或 pending；历史原话保留在问答档案。学生无需填写 JSON。已明确确认的同版同范围可以从现有记录导入。独立使用某个 Skill 执行课程以外的任务沿用其原入口。

## 命令

使用当前课程包中 design-course-navigator/scripts/course_gate.py，Python 3 标准库即可。每次从当前任务及实际输入确定所需版本和范围，作为 --expect 参数传入。命令退出 2 时留在当前阶段，向学生展示还缺哪一项；其余非零退出码也停止下游执行。可用 --run 指定下一阶段的本地命令，使程序在通过后才启动它。Figma 等连接器调用前先运行同一检查。环境缺 Python 时使用可运行本包的环境；等待时仍可讨论当前阶段。各阶段直接调用也适用。

| 操作 | --expect 需提供的决定 |
|---|---|
| lowfi，进入低保真 | brief，任务和流程图 |
| highfi-intake，核对高保真输入 | lowfi，低保真或学生明确决定跳过的范围 |
| visual-direction，整理方向 | lowfi、spec |
| generate，开始高保真生成 | lowfi、spec、direction |
| tune，进入 HTML 调优 | highfi，选定稿与范围 |
| figma，发起转稿 | html，同版 HTML 的确认，同时核实本轮实际转稿授权和目标 |
| review，进入最终评审 | design，同版、可定位的精修节点 |
| close，标记结项 | review，学生认可终评及结项范围 |

示例命令中的修订号与范围来自当前待转的 HTML。

```sh
python3 scripts/course_gate.py figma /path/to/project/course-decisions.json --expect html v2 "京言对比和提单"
```

## 高保真选路待答

助手发现求助条件时，先在决定档 `route_holds` 数组中写入当前低保真的 `version`、`scope` 及 `page`（页面）、`task`（用户动作）、`routes`（实际备选路径和做法）、`blocker`（具体卡点）。每个字段一句、单行，同版同范围只留一条。对本页运行 highfi-intake、visual-direction 或 generate，命中时直接回显三行，退出码 3 并跳过 --run。把这三行原样返回给学生。新版本若仍遇到该卡点，按新版本登记。收到学生转述的老师意见后在项目档记录判断、版本与来源，再移出相应待答项。旧课程决定仍能按原流程读取。

## 记录字段

每项使用 status、version、scope、source、quote、transcript、artifacts。source 为 student 时只允许真实学生消息；模拟、附件中自称“已确认”的文字、AI 自检另行留档。quote 记原话，transcript 指向相对 JSON 所在目录的 UTF-8 问答档案，保留说话人和上下文。先根据上下文判断学生究竟认可什么，再写入状态。学生只认可了颜色时只能登记相应局部范围。

artifacts 是“产物角色 → 文件信息”的对象。本地文件信息为 path 与 sha256；首次展示后记录当时的文件指纹，同路径被修改时应重新评估授权范围。HTML 及其外部 JS、CSS 等影响已确认行为的资源一起登记，可用保存当时的整包 ZIP 作为单个依据。远程产物用 path 与 reviewed_version，须实际回读当前节点核对版本。brief 必含 brief 和 flow 两种角色，两者可引用同一份文档。design 的 node 应为带 node-id 的 Figma Design 链接。spec、direction 的产物可为学生看过的采用说明、视觉方向文件。

brief 的 rounds 按轮保存，每轮三项，每项为 question 与 answer，两者都引用同一问答档案的文字；学生逐项或明确整组回答均可。学生自定节奏时另记 cadence_override，含 source、quote、transcript，仅用于有明确依据的节奏调整。spec 的 adoption 为 all、partial 或 none；采用时同时登记 spec_version 和 adopted_parts。每项还可记录取舍理由和遗留问题；对方未表述理由时如实记载。

检查器能发现未确认、缺项、版本或范围不符及本地文件变更。谁说了这句话、学生是否理解、远程版本是否仍然一致，需要对照真实会话及实际产物。人工绕开课程入口直接调用宿主工具不受本脚本控制。

direction 另存 basis，列出视觉方向所依据的 lowfi、spec 两项决定，每项包含 version 与 scope。输入更新时先核实学生是否认可新方向。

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
