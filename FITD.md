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

## 先登记文件，再写步骤和关系

- `modules` 以模块 ID 为键，`path` 填真实的仓库相对路径。各组引用 `server/task.routes.ts` 都用 `route`，不同目录下的同名文件用不同 ID。不要按功能、接口或调用次数另建模块。
- 一图一文件一框。框内每个函数、每条 HTTP 绑定各占一行；`endpoint` 写完整方法和路径，如 `PATCH /api/tasks/:id`。同一函数多次进入，在 `steps` 中逐次引用同一 `ref`，保留各次序号和关系。
- 矩阵同时列出本次（`target`）与背景（`context`）功能，明细逐项核对本次功能。参与并不表示可改。`access` 只记本步直接读写的对象、方向和条件，调用者不重复登记下游写入。

`features` 中的目标项（`scope: target`）可以用 `edges` 明确关系。以下是一个三步功能的字段片段，不是完整输入：

```json
{"edges": [[1,2,"事件"],[2,3,"调用"]]}
```

每条边是 `[起点步骤号, 终点步骤号, 关系]`，按本功能的 `steps` 从 **1** 起计。写了 `edges` 就要列全关系，工具不会补连相邻步骤。例如上例若再从第 2 步分出一条到第 4 步的调用，完整写法是 `[[1,2,"事件"],[2,3,"调用"],[2,4,"调用"]]`，没有 3 → 4。回调从实际触发方连出，刷新按重新读取的入口记录。省略 `edges` 时，兼容旧的线性 `via` 写法，不适用于分支。

完整的[书架示例输入](skills/fitd/assets/shared.json)和[离线图册](assets/shared.html)演示两个动作共用同一路由，图标回显与侧栏更新各从保存函数返回处引出。可把下方命令中的 `example.json` 换为 `shared.json` 复现。

## 路线 A：在流程仓库生成三类图

在 AI Dev Workflow 根目录，用 Python 3.10+ 执行：

```sh
python skills/fitd/scripts/render.py skills/fitd/assets/example.json fitd-preview --strict --html
```

打开 `fitd-preview/index.html`，可离线高亮功能、按文件反查。去掉 `--html` 只生成 `overview.svg`、`matrix.svg` 和 `F-003.svg`。本仓库已有依赖时，也可运行 `node scripts/build.cjs skills/fitd/assets/example.json fitd-images` 生成 SVG 与 2× PNG。嵌入正文并检查显示效果。仅给出源码或下载绘图工具的指令，不算交付成图。

## 路线 B：在独立 FITD 仓库校验、反查和出图

以下命令在独立的 [FITD 仓库](https://github.com/xjq11029/feature-implementation-traceability-diagram) 根目录运行，**不要在流程仓库或旧版检查器目录运行**。用你自己的输入替换示例，输出目录每次用新名称。

```sh
python fitd.py check skills/fitd/assets/example.json --strict
python fitd.py find skills/fitd/assets/example.json F-003
python fitd.py find skills/fitd/assets/example.json web/useTasks.ts
python fitd.py find skills/fitd/assets/example.json tasks.completed
python fitd.py render skills/fitd/assets/example.json fitd-preview --strict
```

`fitd.py render` 默认生成同款离线图册 `fitd-preview/index.html`，支持高亮和按文件反查。用上面的 `find` 命令核对三个结果：

- `F-003` 有八步，计划只改第 3 步 `state.setCompleted` 和第 8 步 `repo.updateOwned`。
- `web/useTasks.ts` 服务于查看、创建、设置完成三项功能。该文件中只改 `setCompleted`，另外两个函数只做回归。
- `tasks.completed` 的直接写入者只有第 8 步 `repo.updateOwned`，任务编号和所有者都要匹配。不能把调用者也算作写入者。

`--strict` 要求需求与逐步访问齐备，并核对摘要中是否有该方向。**工具校验的是输入描述，不证明实现与描述一致。**

## 多个功能组共用一个项目入口

两种命令都可重复传 `--include 分组.json`。将下面的文件名替换为自己的输入，在相应仓库根目录任选一条运行。`主入口.json` 和各分组的 `mode`、`basis` 必须相同，功能 ID 在合并后全局唯一，仓库相对路径与模块 ID 一一对应。共享模块沿用同一份定义；冲突时报错，不靠先后顺序覆盖。

```sh
# AI Dev Workflow
python skills/fitd/scripts/render.py 主入口.json project-preview --include 查看.json --include 创建.json --strict --html

# 独立 FITD
python fitd.py render 主入口.json project-preview --include 查看.json --include 创建.json --strict
```

合并后按共享路由文件反查：检查各组功能是否齐全、同一文件是否只画一个框。不要把已包含全部功能的示例再作为分组重复传入。

已有分组也可用 `--relations 关系表.json` 指定独立关系，格式为功能 ID 到 `edges` 数组的映射。它必须恰好覆盖合并后的所有本次功能，不能与内联关系混用。独立项目的 `check`、`render` 及两仓的技能脚本均支持。

## 维护离线快照

独立项目负责维护 `skills/fitd/`。本仓库按[快照清单](fitd.lock.json)保留离线所需文件，沿用原有路径和命令。清单按 UTF-8 文本统一换行后记录每个文件的 SHA-256。它用于发现意外差异，不是来源签名。普通使用、构建和测试都不自动访问网络。

升级时先审阅上游的技能、样例和渲染改动，再在获准的范围内同步到本仓库。两个仓库并列放置时，在本仓库根目录运行：

```sh
python scripts/fitd_snapshot.py ../feature-implementation-traceability-diagram --record
pnpm build
pnpm test
python scripts/fitd_snapshot.py ../feature-implementation-traceability-diagram
```

`--record` 只在本地快照与指定的独立项目一致时更新清单，不复制文件、拉取或推送。最后一条还比对三幅示例 SVG 和共享路由图册。更换目录布局时替换 `../feature-implementation-traceability-diagram`。升级后打开正文复核中文、箭头、裁切和三类视图。
