# FITD Kit 维护入口

先读 [README](README.md)。本仓库交付四步 AI 开发流程与可移植的绘图 Skill，不是任务管理应用。

- [WORKFLOW.md](WORKFLOW.md) 是主流程，涉及授权或交接的修改需同步 [TEMPLATE.md](TEMPLATE.md)、[PROMPTS.md](PROMPTS.md) 和 [EXAMPLE.md](EXAMPLE.md)。
- [skills/fitd/SKILL.md](skills/fitd/SKILL.md) 规定先交分层追踪总图，再附矩阵和单功能明细。源码不能替代直接可看的图表。
- `skills/fitd/assets/example.json` 是三类图的样例输入，绘图逻辑在 `skills/fitd/scripts/render.py`。不要手改生成的 SVG，也不要把图当作产品运行证据。
- `assets/workflow.svg`、`assets/design.svg`、`assets/sequence.svg` 是其余三幅手工维护的说明图。根目录 `pnpm build` 生成三图并导出六幅 2× PNG，`pnpm test` 运行校验和清单工具测试。命令前提见首页。
- 首版可选检查器及其专用样例在 [tools/audit](tools/audit/README.md)，不要将该目录的输入当作绘图 Skill 的输入。
- 只提交虚构或明确获准且已脱敏的示例；流程中的模拟批准不授予真实写入、提交或发布权限。
