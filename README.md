# FITD Kit · AI 开发功能追踪工具包

**先决定 AI 可以改什么，再检查它实际改了什么。**

用户只说「勾选任务后标为完成」。这需要改前端状态和数据库更新逻辑，但不代表可以新增提醒接口、完成时间字段或重构整个任务模块。FITD Kit 用一份 JSON 契约把功能、文件、函数、接口、读写和验收串起来，再把**参与功能的代码**和**本次获准修改的代码**分开。

[从需求到验收](WORKFLOW.md) · [五段可复制的 AI 指令](PROMPTS.md) · [契约格式与命令](CONTRACT.md) · [最小模板](template.json) · [MIT](LICENSE)

## 横着看模块，竖着看功能

![Vue 与 Express 功能矩阵：查看、创建、设置完成状态、删除任务，标注每个模块的函数和调用次序](matrix.svg)

- **按行读**：`useTasks.ts` 管理加载、创建、设置完成状态和删除四个操作。对应函数分别是 `loadTasks`、`createTask`、`setCompleted` 和 `removeTask`。
- **按列读**：沿 F-003 的数字 1 到 8，从列表组件发出的事件追到 `repo.updateOwned`。这不是八个都要改的文件。[示例计划](plan.json)只改两个实现函数和两份测试。
- **看细节**：打开 [F-003 单功能图](completion.svg) 查看签名、路由、每步职责、失败边界和验收。两幅图由[同一份契约](example.json)生成，可以直接打开，无需 Mermaid 插件。

这里的 FITD（Feature Implementation Traceability Diagram）是本项目的设计约定，不是新的 UML 标准。仓库提供可运行的检查工具和**虚构的产品设计样例**，不是 Vue 或 Express 应用。

## 三分钟体验

从本目录运行，建议 Python 3.10 或更高版本。只用标准库，无需安装包、联网或配置模型密钥。Git 仅用于可选的暂存区检查及相关测试。

```sh
python fitd.py check example.json
python fitd.py find example.json state
python fitd.py audit example.json plan.json --plan
python fitd.py audit example.json review.json --baseline plan.json
```

前三条检查契约、反查模块和核对计划。最后一条将**模拟交付清单**与已确认计划比对。接着，试试一份应当被拒绝的计划：

```sh
python fitd.py audit example.json overreach.json --plan
```

| 预期发现 | 违反的边界 |
| --- | --- |
| `POST /api/tasks/:id/remind` | 增加了提醒接口 |
| `tasks.remindAt` | 写入了未批准的数据字段 |
| `state.scheduleReminder` | 在原有模块里顺手增加了函数 |
| `T-003-02` 缺失 | 漏掉了“不能改别人的任务”这一验收条件 |

此命令预期退出码为 **1**。只看文件名发现不了这份清单的越界。反过来，如果清单刻意遗漏同文件内的行为变化，工具也看不到它，仍须审查真实代码。

## 用在自己的项目里

1. **确定边界。** 从[纯前端模板](template.json)或[全栈样例](example.json)复制一份到受控目录。用既有用例、ER 与架构决策填写契约。不要把真实业务资料放进公开示例。
2. **画图评审。** 运行 `check` 和 `matrix`，用 `draw` 展开风险最高的功能。确认用户操作、职责和失败路径，不凭空增加层次。
3. **冻结计划。** 用 `draft` 生成草案，填写文件和 `add/edit/reuse`，先做 `audit --plan`，人工确认后单独保存基线。遇到设计缺口先提问，不让实现者自行放宽计划。
4. **实现并验收。** 对照真实差异和测试证据另写交付清单，执行 `audit --baseline`。如需核对暂存路径，在业务仓库根目录追加 `--staged`。详见[完整命令](CONTRACT.md)。

**检查通过不等于产品测试通过。** 工具不会分析源码语义、运行产品测试、自动批准需求或执行 Git 写操作。测试状态是清单中的声明。要检查工具本身，运行 `python -B -m unittest -v test_fitd`。

## 贡献与隐私

请用最小虚构样例说明问题，并为行为变更附上正反测试。不要发布真实仓库路径、用户记录、邮箱、访问凭据、内部域名或含身份信息的截图。忽略规则只能减少误收文件，不能代替人工检查。维护入口见 [AGENTS.md](AGENTS.md)。

以 [MIT 许可证](LICENSE) 开源。
