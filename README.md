# FITD Kit · AI 开发流程与功能实现追踪图

用户只要求「勾选任务后，刷新页面仍然是已完成」。从按钮到数据库要经过八个步骤，**这次真的需要改八个文件吗？** 在这个例子里，只有两个实现函数需要改，另外六步只读复用。提醒、积分和完成时间都不在需求里。

[从第一步开始](WORKFLOW.md) · [复制交付模板](TEMPLATE.md) · [查看完整案例](EXAMPLE.md) · [把指令交给 AI](PROMPTS.md) · [绘图 Skill](skills/fitd/SKILL.md)

## 先看一张完整的功能追踪图

![分层功能实现追踪图：把功能目标、Vue 组件、Express 路由与服务、数据写入和验收连在一起](assets/overview.png)

从左上角的 `requestChange()` 沿实线往右，在 `patchTask()` 处跟随 HTTP 请求进入后端，再往左读到 `updateOwned()`。虚线表示验收核对，不表示数据库去调用测试。**没有这张总图，只有矩阵或步骤清单，不算交付完整的 FITD。**

## 从需求到验收，只交接四次

| 阶段 | AI 在这一轮做什么 | 到哪里停 |
| --- | --- | --- |
| 1. 生成需求设计包 | 澄清疑问，整理用例、ER、架构、功能、FITD、模块契约、时序、验收和排除项 | 等人确认设计，不写实现 |
| 2. 只生成实现计划 | 按功能列出新增、修改、只读复用的文件和函数，说明接口、字段、依赖、回归和撤回 | 等人批准具体计划 |
| 3. 按计划实现 | 先复现，再做最小修改；单独记录实际变化 | 发现缺口先停，说明影响后重新确认 |
| 4. 反向检查 | 从需求找遗漏，从每项真实差异找越界，核对正反测试与恢复路径 | 交验收证据，未测不写通过；发布需另行授权 |

![设计、计划、实现与验收四个阶段及退回条件](assets/workflow.png)

第一次使用，复制[第一段指令](PROMPTS.md)，填入你的需求。已有项目先找真实入口和证据；从零开发先标为拟建。纯前端功能不需要为了画图而增加后端。

## FITD 的三张必交图

FITD（Feature Implementation Traceability Diagram）是本项目的工程约定，不是新的 UML 标准。三张图使用同一份[绘图数据](skills/fitd/assets/example.json)，分别回答三个问题。

| 直接打开高清图 | 要回答的问题 |
| --- | --- |
| [① 分层功能追踪总图](assets/overview.png) | 一次用户操作怎样经过前后端，结果由哪些验收条件核对？ |
| [② 模块与功能矩阵](assets/matrix.png) | 同一文件有哪些函数，分别支持哪些功能？ |
| [③ 单功能实现明细](assets/F-003.png) | 各步的签名、职责、读写、失败恢复和修改权限是什么？ |

<details>
<summary>展开矩阵和单功能明细</summary>

![模块与功能矩阵](assets/matrix.png)

![F-003 单功能实现明细](assets/F-003.png)

</details>

[Vue + Express 完整案例](EXAMPLE.md)还包含[用例、ER 与架构合图](assets/design.png)和[成功、拒绝、超时时序图](assets/sequence.png)。这是虚构设计和评审演练，不是已运行的业务系统。

## 用在自己的项目里

- **只读或带着 AI 走流程**：无需安装。把[四步主文](WORKFLOW.md)和[模板](TEMPLATE.md)交给 AI，约定每一轮允许的动作。已有可用的设计就引用，不为凑数量制造重复文档。
- **复用绘图能力**：把 `skills/fitd/` 整个目录交给支持 Skill 的宿主，或者让 AI 直接阅读 [SKILL.md](skills/fitd/SKILL.md) 与[关系约定](skills/fitd/references/notation.md)。要求先渲染、打开检查，再嵌图。不要用 JSON、Mermaid 或 SVG 源文本替代成图。
- **从数据出图**：在仓库根目录用 Python 3.10+ 运行下列命令，无第三方 Python 依赖。真实项目用自己的输入文件和新输出目录；已有同名图时脚本会停止，不覆盖旧成果。

```sh
python skills/fitd/scripts/render.py skills/fitd/assets/example.json fitd-preview
```

生成的 `overview.svg`、`matrix.svg` 和 `F-003.svg` 可直接用浏览器打开。如果聊天或文档界面只显示源码，请改用 PNG 预览。仓库中的六幅示例图已提供 2× PNG 和可缩放 SVG。

## 维护与验证

只需要看图时不用构建。要重建示例或把自定义输入导出为 PNG，请准备 Python 3.10+、Node.js、pnpm 和可用的中文字体（如微软雅黑、苹方或 Noto Sans CJK SC），在根目录运行：

```sh
pnpm install
pnpm build
pnpm test
```

`pnpm build` 从技能样例重建三幅 FITD，并把这三幅和另外三幅说明图导出为 2× PNG。`pnpm test` 核对成图、链接、技能行为和旧版清单工具。自定义数据可用 `node scripts/build.cjs 输入.json 新输出目录`，只写新目录。改图后仍需在实际查看器里检查字形和箭头。

旧版命令行检查工具已迁至 [tools/audit](tools/audit/README.md)，作为可选补充保留。旧工具的清单数据和绘图输入不是同一种格式。工具无法替你授权需求，也不能以声明一致代替产品实测。

所有示例都使用虚构数据。请勿把真实凭据、原始日志、个人信息或私有仓库路径写入公开材料。以 [MIT 许可证](LICENSE) 开源。
