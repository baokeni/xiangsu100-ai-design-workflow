# xiangsu100-ai-design-workflow

这是2026-11-06的课程整合版v0.4.2。第5步采用：**已有HTML → 官方网页捕获 → 保留捕获生成的Figma原生层 → 展示 → 有具体偏差再局部修正**。使用`generate_figma_design`及其返回的官方SDK捕获网页，不另写Figma构建代码重建页面、组件或变量。默认保持源布局，不主动加Auto Layout。当前整包版本为 v0.4.2。

按项目当前进度选择需要的环节，已有材料和确认继续沿用：

| 步骤 | Skill入口 | 主要产物 |
| --- | --- | --- |
| 1. 先讲清需求 | [design-course-navigator](skills/design-course-navigator/SKILL.md) | 需求/操作流程、确认项、下一步任务与项目档案起点 |
| 2. 低保真探索（按需） | [cn-app-lowfi](skills/cn-app-lowfi/SKILL.md) | 手机灰阶HTML、必要状态、采用稿与结构决策 |
| 3. 高保真生成 | [design-highfi-generate](skills/design-highfi-generate/SKILL.md) | 高保真HTML、UI图片候选或独立素材，以及参考与选择依据 |
| 4. 人工调优与HTML确认 | [design-html-confirm](skills/design-html-confirm/SKILL.md) | 按反馈修订的当前稿、实际检查与认可范围 |
| 5. Figma转稿精修 | [figma-design-handoff](skills/figma-design-handoff/SKILL.md) | 官方捕获生成的原生Design层、链接与预览，按具体偏差局部精修 |
| 6. 最终校验 | [design-final-check](skills/design-final-check/SKILL.md) | 旧问题闭环、任务走查、残余问题/证据缺口与回流安排 |

本次合并低保真的Apple官方系统组件与IconPark实际接入规则，保留已有阶段交接、关键决策与过程记录。

第1步已经包含课程导航和输入确认。第4步需要将图片还原成HTML时，可按需使用[space-image2proto](skills/space-image2proto/SKILL.md)；它是还原方法，不增加主线步骤。已有确认HTML可直接进入第5步，不需要先做额外检测或补齐过程报告。

## 下载与使用

[下载完整 Skill 包 v0.4.2](https://github.com/baokeni/xiangsu100-ai-design-workflow/raw/refs/heads/main/downloads/课程设计六步Skill包-v0.4.2.zip)，解压后保留完整目录。也可通过 GitHub 页面 Code → Download ZIP 下载仓库。

## 从这里开始

1. 阅读[安装、实际读取与接续](docs/开始使用.md)，选择当前需要的完整Skill文件夹。
2. 提供现有项目资料、当前稿、已确认内容和这次要做的事；AI先继承已有结论，再补真正影响本轮的缺口。
3. 有阶段交接或重要修改时，AI在项目已有位置简记；普通转稿先给效果。需要时可从[轻量模板](templates/项目过程与交接.md)开始，不要求学生手填全部字段。

[阶段交接与记录说明](docs/阶段交接与过程记录.md)解释各环节怎样传递材料；[作品集、面试与个人AI工作流](docs/作品集面试与个人工作流.md)解释如何按需使用这些真实记录。

## 这版怎样使用

普通转稿直接保留官方捕获生成的原生层及源字体引用、素材和布局，不人工重建组件/变量，不默认布局重组或逐项审计。字体不单列新门槛，也不例行统一替换；实际出现缺字、错误、编辑受阻或漏内容、错位时，再修相关区域。技术排障参考按需读取。

本包保留六步主线与原有技术名，第5步为0.3.5；导航和最终校验只同步“转稿不自动启动完整评审”的边界。打包检查见[版本与验证说明](docs/版本与验证说明.md)。用户是否采用、后续试用或正式评审按实际发生情况说明。

所有Skill均保留完整的`SKILL.md`、`references/`、`agents/`及实际存在的`scripts/`、`assets/`。包内链接指向随包内容；教师实验日志、真实项目原图/冻结输入和历史版本不随本候选分发。第三方资产的原许可、来源文件保留在各Skill内，不因整包收录改变。
