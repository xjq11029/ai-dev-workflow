# AI Dev Workflow 维护入口

先读 [README](README.md)。本仓库维护 AI 软件开发流程与工程约束规范，含四步交接、九项设计、模板、分阶段提示词和虚构案例。不是任务管理应用，也不自动批准改动。

- [WORKFLOW.md](WORKFLOW.md) 是流程依据。改变审批、交接或验收要求时，同步 [TEMPLATE.md](TEMPLATE.md)、[PROMPTS.md](PROMPTS.md) 和 [EXAMPLE.md](EXAMPLE.md)。
- 从功能需求出发，以函数实现为核心，沿调用关系定位直接的数据访问边界。先交分层功能追踪总图，再附含背景功能的模块矩阵与本次功能的明细。正文嵌入可直接观看的图，源码和测试声明不能替代渲染结果和行为证据。
- 以仓库相对路径识别文件。跨组共用同一模块 ID，同名不同目录分开。一图一文件一框，函数和完整 HTTP 绑定各一行，多次进入保留各次序号。按明确关系连线，不把分支、回调或刷新串成顺序调用。引用不授予修改权限。
- [FITD](https://github.com/xjq11029/feature-implementation-traceability-diagram) 独立维护格式、绘图和反查。本仓库的 [Skill](skills/fitd/SKILL.md) 是离线快照；升级按[接入说明](FITD.md)核对上游，不在两处分别修改渲染器。
- `assets/workflow.svg`、`assets/design.svg`、`assets/sequence.svg` 手工维护。根目录 `pnpm build` 重建 FITD、六幅 2× PNG 和书架离线图册，`pnpm test` 离线验收。不要手改生成的图。命令前提见首页。
- [计划与交付清单检查器](tools/audit/README.md) 是可选旧工具，其契约与绘图输入不同。样例中的批准不授予实际写入、提交或发布权限。
- 公开内容只用虚构或已获许可且脱敏的数据，禁止泄露业务材料、个人路径和凭据。
