# 设计方案生成 Skill 2.0 · 课程六步

v2.0.0 · 本地独立版 · 2026-12-25

解压后把**整个文件夹**和自己的项目目录交给能读取本地文件、运行脚本的 AI。第一句话可以直接复制。

> 请读取这个文件夹里的 README.md 和 skills/design-course-navigator/SKILL.md，核对 v2.0.0，整个项目只用这套六步流程。我会分批发资料，等我说发完再一起看。先听我的思路，每一步等我确认，帮我持续整理设计过程档案。

已经有稿时，补一句“我已做到哪一步、想接着修改哪个版本的哪里”，附原件或能定位的链接。无需重新走完已经确认的部分。

[开始使用](docs/开始使用.md) · [项目交接](docs/阶段交接与过程记录.md) · [版本与验证](docs/版本与验证说明.md) · [作品集、面试与个人工作流](docs/作品集面试与个人工作流.md)

## 你和 AI 怎样配合

| 阶段 | 学生要做的判断 | AI 交付什么 |
| --- | --- | --- |
| [01 先讲清需求](skills/design-course-navigator/SKILL.md) | 谁在什么场景卡住了？哪些是已有业务规则？ | 设计任务说明、用户交互流程图、关键默认值与例外 |
| [02 低保真探索](skills/cn-app-lowfi/SKILL.md) | 有自己的稿就讲思路。没画时先说想法，再比较和组合策略 | 围绕学生稿讨论，或为关键页先出三版简要框架，选定后制作一套能点的低保真 |
| [03 高保真生成](skills/design-highfi-generate/SKILL.md) | 决定规范采用范围、视觉风格，再选制作方式 | 对比 HTML、整页图片、HTML 加局部生图，推荐一种，获准后出稿 |
| [04 人工调优与 HTML 确认](skills/design-html-confirm/SKILL.md) | 哪些地方改，哪些必须保留？ | 当前稿、前后变化与相关交互复验；整页图片可按需[还原为 HTML](skills/space-image2proto/SKILL.md) |
| [05 Figma 转稿与精修](skills/figma-design-handoff/SKILL.md) | 选目标和范围，决定自己粘贴还是授权直接转稿 | [单页或多画板复制页](skills/figma-design-handoff/references/copy-page.md)或目标节点，实际转入后核对尺寸、整数坐标、苹方、可编辑性和 Apple 组件 |
| [06 最终校验](skills/design-final-check/SKILL.md) | 判断原问题解决到什么程度，哪些问题继续改或保留 | 依据原任务与反例编写校验报告，区分通过、未测、暂停和结项 |

有布局、交互或视觉参考都可以发。没有图时，AI 会先检查能否读取你已授权的 Eagle 收藏，找不到合适的也能继续。老师意见按需参考，技术问题由 AI 先排查。

## 你会拿到一份可打开的设计过程档案

每步都能回看 **六步成果、设计决策、个人贡献、AI 协作复盘**。可以从问题跳回某一版的流程图、原型或设计稿，补写个人笔记并导出。重要取舍在当时讨论，小调整由 AI 顺手记录。确认每步成果时一起核对这段记录，想补充就直接说。

项目目录里的 `设计过程档案.html` 可以单独打开。联网原件仍需原权限，笔记只在当前浏览器暂存。换电脑前记得导出笔记，继续设计还需带上项目目录和相关源稿。请先检查内容和权限再转发。

## AI 从这里接手

先从本包根目录执行版本核对，保持原有安装不变。六个主流程加一个第 4 步辅助方法。按需读本版对应入口及[确认规则](skills/design-course-navigator/references/course-gate.md)，仅对学生项目写入成果。第一次用先等学生提供自己的项目，不指定练习题。

```sh
python3 skills/design-course-navigator/scripts/verify_release.py VERSION_MANIFEST.json skills
```

按[档案生成说明](skills/design-course-navigator/references/archive.md)更新展示记录并生成 HTML。仅把本步真实发生的内容写进档案。学生确认当前版本和范围后才推进，同版同范围的已有确认直接沿用。验证报告、阶段记录和 AI 建议均不能代替学生的选择。
