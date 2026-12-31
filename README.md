# AI Dev Workflow · AI 软件开发流程与工程约束规范

**先确认要交付什么，再批准可以改什么，最后用实际差异和测试结果验收。** 这套流程把需求、设计、实现范围和验收依据放在同一份任务记录里，让接手的 AI 知道本轮能做什么、什么时候必须停下来问人。

[四步流程](WORKFLOW.md) · [交付模板](TEMPLATE.md) · [分阶段提示词](PROMPTS.md) · [Vue + Express 案例](EXAMPLE.md) · [FITD 独立工具](https://github.com/xjq11029/feature-implementation-traceability-diagram) · [MIT](LICENSE)

第一次使用，把下面这段话和你的需求一起交给 AI：

> 阅读本项目的 WORKFLOW.md 与 TEMPLATE.md。我的需求是【填写一句可以观察到结果的需求】。只做第一步：先澄清影响行为的问题，交付九项设计和可直接查看的图片，明确这次不做什么。等我确认再排计划，不写业务代码。

## 从需求到验收，分四步授权

| 阶段 | AI 在这一轮做什么 | 到哪里停 |
| --- | --- | --- |
| 1. 生成需求设计包 | 澄清疑问，整理用例、ER、架构、功能、FITD、模块契约、时序、验收和排除项 | 等人确认设计，不写实现 |
| 2. 只生成实现计划 | 按功能列出新增、修改、只读复用的文件和函数，说明接口、字段、依赖、回归和撤回 | 等人批准具体计划 |
| 3. 按计划实现 | 先复现，再做最小修改；单独记录实际变化 | 发现缺口先停，说明影响后重新确认 |
| 4. 反向检查 | 从需求找遗漏，从每项真实差异找越界，核对正反测试与恢复路径 | 交验收证据，未测不写通过；发布需另行授权 |

![设计、计划、实现与验收四个阶段及退回条件](assets/workflow.png)

已有项目先找真实入口和证据；从零开发先标为拟建。纯前端功能不需要为了画图而增加后端。

## 一次勾选经过八步，为什么只改两处？

> **FITD 首要设计原则**：不应该只是结构图，而应该是以功能需求为起点、以函数实现为核心、以调用关系为连接、以数据访问为边界的可追踪模型。

用户只要求「勾选任务后，刷新页面仍然是已完成」。提醒、积分和完成时间不在范围内。以下是[完整案例](EXAMPLE.md)的第 5 项设计交付物：**功能实现追踪图（FITD）**。

![分层功能实现追踪图：把功能目标、Vue 组件、Express 路由与服务、数据写入和验收连在一起](assets/overview.png)

沿 F-003 标出的事件、调用和 HTTP 关系，从 `requestChange()` 追到 `PATCH /api/tasks/:id`，再到 `updateOwned()`。八步中只改第 3 步 `state.setCompleted` 和第 8 步 `repo.updateOwned`，其余六步只读复用。从 `tasks.completed` 反查，只有第 8 步直接写入，且任务编号和所有者必须同时匹配。刷新由已有的 F-001 重新读取，不是第 9 步。

**一图一文件一框。** 以仓库相对路径识别文件。各功能组引用同一文件时共用一个模块 ID，不同目录的同名文件分开。框内每个函数、每条完整的 HTTP 绑定（方法 + 路径）各占一行；多次进入保留各次序号。看关系标注，不按相邻位置猜调用。

用[共享路由图册](assets/shared.html)实操：下载后离线打开，交替选择「收藏一本书」与「取消收藏」，对照同一路由下的不同分支。[示例数据](skills/fitd/assets/shared.json)与任务清单案例独立。

### 三类图必须一起交付

FITD 是工程约定，不是 UML 标准。三张图使用同一份[绘图数据](skills/fitd/assets/example.json)，分别回答三个问题。

| 直接打开高清图 | 要回答的问题 |
| --- | --- |
| [① 分层功能追踪总图](assets/overview.png) | 一次用户操作怎样经过前后端，结果由哪些验收条件核对？ |
| [② 模块与功能矩阵](assets/matrix.png) | 同一文件的函数和接口分别支持哪些本次功能和背景功能？ |
| [③ 单功能实现明细](assets/F-003.png) | 各步的签名、职责、读写、失败恢复和修改权限是什么？ |

<details>
<summary>展开矩阵和单功能明细</summary>

![模块与功能矩阵](assets/matrix.png)

![F-003 单功能实现明细](assets/F-003.png)

</details>

[Vue + Express 完整案例](EXAMPLE.md)还包含[用例、ER 与架构合图](assets/design.png)和[成功、拒绝、超时时序图](assets/sequence.png)。这是虚构设计和评审演练，不是已运行的业务系统。

## 流程与工具怎样配合？

| 你现在要做的事 | 去哪里 |
| --- | --- |
| 确定设计、审批、实现与验收边界 | 使用本仓库的[流程](WORKFLOW.md)、[模板](TEMPLATE.md)和[提示词](PROMPTS.md)，无需安装工具 |
| 离线生成三类图，按文件反查功能 | 用本仓库的 [FITD Skill 快照](skills/fitd/SKILL.md) 生成 SVG；加 `--html` 可生成支持高亮和反查的离线图册 |
| 在命令行校验、查询或参与绘图工具开发 | 使用独立的 [FITD 项目](https://github.com/xjq11029/feature-implementation-traceability-diagram)，`fitd.py render` 默认附离线图册。两边都能用 `--include` 合并多组输入，见[接入示例](FITD.md) |

在**本仓库根目录**用 Python 3.10+ 试画示例：

```sh
python skills/fitd/scripts/render.py skills/fitd/assets/example.json fitd-preview --strict
```

默认生成 `overview.svg`、`matrix.svg` 和 `F-003.svg`。在命令末尾加 `--html`，还可打开 `fitd-preview/index.html` 高亮功能、按文件反查。已有同名图时脚本会停止。真实任务请换成自己的输入和新目录。文档和对话优先直接嵌入 PNG，不能只交 JSON、绘图代码或 XML 源文本。

## 维护与验证

只需要看图时不用构建。要重建示例或把自定义输入导出为 PNG，请准备 Python 3.10+、Node.js、pnpm 和可用的中文字体（如微软雅黑、苹方或 Noto Sans CJK SC），在根目录运行：

```sh
pnpm install
pnpm build
pnpm test
```

`pnpm build` 从技能样例重建三幅 FITD，并把这三幅和另外三幅说明图导出为 2× PNG，另生成书架示例的离线图册。`pnpm test` 核对成图、链接、FITD 快照、技能行为和旧版清单工具。自定义数据可用 `node scripts/build.cjs 输入.json 新输出目录`，只写新目录。改图后仍需在实际查看器里检查字形和箭头。

旧版命令行检查工具已迁至 [tools/audit](tools/audit/README.md)，作为可选补充保留。旧工具的清单数据和绘图输入不是同一种格式。工具无法替你授权需求，也不能以声明一致代替产品实测。

所有示例都使用虚构数据。请勿把真实凭据、原始日志、个人信息或私有仓库路径写入公开材料。以 [MIT 许可证](LICENSE) 开源。
