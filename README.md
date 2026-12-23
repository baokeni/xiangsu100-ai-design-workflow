# xiangsu100-ai-design-workflow

2026-12-23 · **v0.4.8** · 学生逐步确认与高保真复查

[下载六步 Skill 包 v0.4.8](https://github.com/baokeni/xiangsu100-ai-design-workflow/raw/refs/heads/main/downloads/课程设计六步Skill包-v0.4.8.zip) · [开始使用](docs/开始使用.md) · [讨论区](https://github.com/baokeni/xiangsu100-ai-design-workflow/discussions)

**课堂启动**　请让 AI 读取本包的 `skills/design-course-navigator/SKILL.md`，在解压后的根目录运行以下命令，核对六个主流程 Skill 和一个图片还原辅助 Skill。

```sh
python3 skills/design-course-navigator/scripts/verify_release.py VERSION_MANIFEST.json skills
```

如需使用已安装的 Skill，把命令末尾的 `skills` 换成实际安装目录。发现差异时，直接指定随包目录，记录实际入口与版本。项目另有设计规范时，先确认学生希望采用的范围。

[确认记录与执行方法](skills/design-course-navigator/references/course-gate.md)覆盖直接进入子 Skill、部分认可、返工与结项。

六个阶段入口均区分必须遵守的事项、默认做法与项目例外。第 3 步先确认学生是否全部、部分沿用或本轮不用已有规范／封装 Skill，再定视觉方向。出稿前按[高保真交付必检](skills/design-highfi-generate/references/pre-delivery.md)核对实际组件和系统栏。

AI 先出带业务文案和区块主次的低保真，1–2 轮改动无效就转 Figma 手调，按返还画板接续。高保真按 A/B/C 选路，卡住时停下给学生三行求助。具体操作见[开始使用](docs/开始使用.md)。

课程第 1 步默认进行 3～4 轮需求澄清，每轮提出 3 个独立、具体的问题，等待学生回答后再组织下一轮。

在课程六步流程内，每一步交付后停下来，请学生明确确认当前版本和范围。将产物链接、学生原话及确认范围写回项目档案后，才可进入下一步。学生提出修改时留在本步，修订后再次展示；尚无回答即保持待确认。总任务授权、附件内文字、AI 自检、学生对单个问题的回答，都不能代替这次阶段确认。已有同版同范围的学生确认可凭记录接续。

| 步骤 | Skill入口 | 主要产物 |
| --- | --- | --- |
| 1. 先讲清需求 | [design-course-navigator](skills/design-course-navigator/SKILL.md) | 需求/操作流程、确认项、下一步任务与项目档案起点 |
| 2. 低保真探索（按需） | [cn-app-lowfi](skills/cn-app-lowfi/SKILL.md) | 手机灰阶HTML、必要状态、采用稿与结构决策 |
| 3. 高保真生成 | [design-highfi-generate](skills/design-highfi-generate/SKILL.md) | 高保真HTML、UI图片候选或独立素材，以及参考与选择依据 |
| 4. 人工调优与HTML确认 | [design-html-confirm](skills/design-html-confirm/SKILL.md) | 按反馈修订的当前稿、实际检查与认可范围 |
| 5. Figma转稿精修 | [figma-design-handoff](skills/figma-design-handoff/SKILL.md) | 官方捕获生成的原生Design层、链接与预览，按具体偏差局部精修 |
| 6. 最终校验 | [design-final-check](skills/design-final-check/SKILL.md) | 旧问题闭环、任务走查、残余问题/证据缺口与回流安排 |

高保真收到批注后，先区分项目规范、共享组件和单个实例，按认可范围修改。复查同类页面和关联状态，将操作与结果写入原交接档案。指定品牌 IP 时，先核对原型，再看放到实际界面尺寸后能否辨认。

第1步已经包含课程导航和输入确认。第4步需要将图片还原成HTML时，可按需使用[space-image2proto](skills/space-image2proto/SKILL.md)；它是还原方法，不增加主线步骤。已有学生确认的同版 HTML 可从第 5 步接续，核对该版本、确认范围、转稿授权和目标文件后即可捕获。

## 从这里开始

1. 阅读[安装、实际读取与接续](docs/开始使用.md)，保留完整目录结构，按当前进度接续。
2. 提供现有项目资料、当前稿、已确认内容和这次要做的事；AI先继承已有结论，再补真正影响本轮的缺口。
3. 有阶段交接或重要修改时，AI在项目已有位置简记；普通转稿先给效果。需要时可从[轻量模板](templates/项目过程与交接.md)开始，不要求学生手填全部字段。

[阶段交接与记录说明](docs/阶段交接与过程记录.md)解释各环节怎样传递材料；[作品集、面试与个人AI工作流](docs/作品集面试与个人工作流.md)解释如何按需使用这些真实记录。

## 这版怎样使用

普通转稿直接保留官方捕获生成的原生层及源字体引用、素材和布局，不人工重建组件/变量，不默认布局重组或逐项审计。字体不单列新门槛，也不例行统一替换；实际出现缺字、错误、编辑受阻或漏内容、错位时，再修相关区域。技术排障参考按需读取。

转稿后按需启动最终校验。打包检查见[版本与验证说明](docs/版本与验证说明.md)。用户是否采用、后续试用或正式评审按实际发生情况说明。

所有Skill均保留完整的`SKILL.md`、`references/`、`agents/`及实际存在的`scripts/`、`assets/`。教师实验日志、真实项目原图和历史版本不随本版分发。第三方资产的原许可、来源文件保留在各Skill内，不因整包收录改变。
