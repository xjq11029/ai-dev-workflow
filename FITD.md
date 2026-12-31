# 在 AI Dev Workflow 中使用 FITD

[返回流程](WORKFLOW.md) · [FITD 独立项目](https://github.com/xjq11029/feature-implementation-traceability-diagram) · [离线 Skill](skills/fitd/SKILL.md) · [样例输入](skills/fitd/assets/example.json) · [字段说明](skills/fitd/references/notation.md)

**AI Dev Workflow 决定何时交图、怎样审查和何时停下。FITD 决定如何记录模块与函数的关系，并把同一份输入画成三类图。** 两个项目可以分开使用。不需要把真实业务资料上传到 GitHub。

> **首要设计原则**：不应该只是结构图，而应该是以功能需求为起点、以函数实现为核心、以调用关系为连接、以数据访问为边界的可追踪模型。

**正向**：F-003 → 入口和事件 → 具体函数与 HTTP 绑定 → `repo.updateOwned` 按所有权写 `tasks.completed`。**反向**：从该字段查到真正的写入者，再顺着调用关系核对 F-003 和不允许写入的条件。验收是核对关系，不是新的运行步骤。

## 按阶段交接

| 阶段 | 给 FITD 的材料 | 审查时必须看什么 |
| --- | --- | --- |
| 1. 设计 | 目标、模块、函数、事件或 HTTP、读写、禁止项、验收编号 | `mode: design`。分层总图、矩阵和每个本次功能的明细都能直接打开。未确认的动作标「待定」 |
| 2. 计划 | 选定功能，逐项写复用、新增、修改和原因 | 总图上经过的模块不等于获准修改的模块。保存批准版，记录业务基点、绘图输入和版本 |
| 3. 实现 | 按批准版核对实际差异，另存观察结果 | 遇到额外接口、字段或依赖先停。不得改写原输入来掩盖越界 |
| 4. 验收 | 独立的 `mode: actual` 输入；每个本次步骤提供 `evidence` | 并排对照设计与实装；从实际文件反查功能、批准项与测试结果。「待核实」不是通过 |

## 路线 A：只下载了流程仓库

在 AI Dev Workflow 根目录，用 Python 3.10+ 执行：

```sh
python skills/fitd/scripts/render.py skills/fitd/assets/example.json fitd-preview --strict
```

打开新目录中的 `overview.svg`、`matrix.svg`、`F-003.svg`。本仓库已有依赖时，也可运行 `node scripts/build.cjs skills/fitd/assets/example.json fitd-images` 生成 SVG 与 2× PNG。嵌入正文并检查显示效果。仅给出源码或下载绘图工具的指令，不算交付成图。

## 路线 B：需要离线图册或双向查询

以下命令在独立的 [FITD 仓库](https://github.com/xjq11029/feature-implementation-traceability-diagram) 根目录运行，**不要在流程仓库或旧版检查器目录运行**。用你自己的输入替换示例，输出目录每次用新名称。

```sh
python fitd.py check skills/fitd/assets/example.json --strict
python fitd.py find skills/fitd/assets/example.json F-003
python fitd.py find skills/fitd/assets/example.json web/useTasks.ts
python fitd.py find skills/fitd/assets/example.json tasks.completed
python fitd.py render skills/fitd/assets/example.json fitd-preview --strict
```

打开 `fitd-preview/index.html` 即可离线读图。按 F-003 查到八步；按 `web/useTasks.ts` 查到查看、创建、设置完成三项功能。本次计划只有 `state.setCompleted` 可以改，另两个函数是回归边界。按 `tasks.completed` 查到第 8 步、写入方向和所有权条件。`--strict` 要求需求与逐步访问齐备，并核对摘要中是否有该方向；不证明描述真实。**校验器读取的是描述，不替人判断实现与描述是否一致。**

## 维护离线快照

独立项目负责维护 `skills/fitd/`。本仓库保留该目录的五个文件，让旧路径、离线出图和已有指令继续工作。[快照清单](fitd.lock.json)按 UTF-8 文本统一换行后记录每个文件的 SHA-256。它用于发现意外差异，不是来源签名。普通使用、构建和测试都不自动访问网络。

升级时先审阅上游的技能、样例和渲染改动，再在获准的范围内同步到本仓库。两个仓库并列放置时，在本仓库根目录运行：

```sh
python scripts/fitd_snapshot.py ../feature-implementation-traceability-diagram --record
pnpm build
pnpm test
python scripts/fitd_snapshot.py ../feature-implementation-traceability-diagram
```

`--record` 只在本地快照与指定的独立项目一致时更新清单，不复制文件、拉取或推送。最后一条还比对三幅示例 SVG。更换目录布局时替换 `../feature-implementation-traceability-diagram`。升级后打开正文复核中文、箭头、裁切和三类视图。
