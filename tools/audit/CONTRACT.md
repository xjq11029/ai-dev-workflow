# AI Dev Workflow · 旧版清单契约与检查命令

[首页](README.md) · [流程](../../WORKFLOW.md) · [最小可用契约](template.json) · [完整契约](example.json)

文件采用 UTF-8 JSON。`version: 1` 是格式版本，不是审批记录。固定字段集合，键名拼错或重复会报错；列表区分大小写。路径相对于**业务仓库根目录**，用 `/`，不写盘符、通配符、上级目录或私有路径。

## 契约：为每项功能声明一条主路径

| 层次 | 必填项 | 约束 |
| --- | --- | --- |
| 根 | `version`、`title`、`out_of_scope`、`modules`、`features` | `out_of_scope` 至少一项，供人评审；工具不理解自然语言禁令 |
| `modules` | 模块 ID → `path`、`role` | 一个主要源文件一个模块；ID 以拉丁字母开头，不能带点。不得有孤立模块 |
| `features` | 功能 ID → 下面的功能字段 | 如 `F-003`，最少三位数字，不分配给别的功能 |
| 功能 | `goal`、`precondition`、`steps`、`reads`、`writes`、`dependencies`、`success`、`failures`、`checks` | 文本单行；读、写、依赖为精确字符串列表，可为空；至少一条失败或边界说明 |
| `steps` | `via`、`ref`、`signature`、`duty` | 按调用方向排列；`ref` 是 `模块ID.符号名`。同一符号复用时签名和职责必须一致 |
| `checks` | 测试 ID → `kind`、`path`、`given`、`when`、`then` | 如 `T-003-01`，全契约唯一；每项功能至少一个 `positive` 和一个 `negative`。测试文件可复用，不能当实现文件 |

`via` 表示**上一步如何到达这一步**。`entry` 只出现一次且必须在开头；`call` 表示调用；`emit` 表示发事件后由当前处理函数接收；`http` 用 `方法 /路径` 表示接口，下一步必须是 `dispatch`。路由 ID 是设计标识，不要求专门编一个同名函数。非 HTTP 步骤的签名以参数列表开始，例如 `(id, next) → Promise<Status>`。它是给人看的签名，不是可执行的 TypeScript，也不做类型检查。

`reads` 和 `writes` 记录影响业务判断或结果的读写对象，不枚举每个临时变量。可用 `tasks.completed` 表达字段写入，`tasks.deleteOwnedRow` 表达删行。`dependencies` 只登记本次需要引入的外部依赖。已有框架不必反复列入。`failures` 和 `checks` 语义上的覆盖关系需人工检查。

## 计划与交付：同一种格式，两种状态

| 字段 | 说明 |
| --- | --- |
| `feature` | 一次一项。不能借其他功能已登记的路由或文件来扩大本次授权 |
| `files` | 本次实际新增或修改的文件，非空。必须来自这条链中的模块或此功能的验收文件 |
| `symbols` | 所有步骤（含绑定）逐项标 `add`、`edit` 或 `reuse`。实现文件与 `add/edit` 所在模块必须互相对应；测试路径独立核对 |
| `http`、`reads`、`writes`、`dependencies` | 整条功能链应具备的接口、读写效果和此次引入的依赖，按集合精确匹配；不是只列改动行 |
| `tests` | 验收编号 → 状态。计划必须全部 `todo`。交付只有全部声明为 `pass` 才过；`fail`、`blocked`、`todo` 均不通过 |

`draft` 输出的是**未完成的草案**，起初 `files` 为空、所有符号都是 `reuse`。评审者需先填写真实改动和新增项。仅增加测试也可以，但至少要有一份真实变化的测试文件。删除功能、重命名、数据迁移、包管理清单等未建模的变更不应塞进本示例；先独立评审，再选择合适的检查方法。

## 命令参考

在工具包根目录运行。以下输入均为虚构样例。Windows 上若终端中文显示不正确，可用 `python -X utf8` 代替 `python`。

```sh
python fitd.py check example.json
python fitd.py find example.json state
python fitd.py find example.json repo.updateOwned
python fitd.py find example.json "PATCH /api/tasks/:id"
python fitd.py matrix example.json -o overview.local.svg
python fitd.py draw example.json F-003 -o detail.local.svg
python fitd.py draft example.json F-003 -o draft.local.json
python fitd.py audit example.json plan.json --plan
python fitd.py audit example.json review.json --baseline plan.json
python -B -m unittest -v test_fitd
```

`find` 精确匹配功能编号、模块 ID、模块路径、符号或 HTTP 方法与路径。`draw` 和 `matrix` 输出独立 SVG，无脚本、远程资源或渲染服务。`-o` 只创建新文件，不覆盖。更新样例时，先生成到新名字，审查后替换相应图，再运行测试。省略 `-o` 输出到终端。

### 对照实际 Git 暂存区（可选）

假设工具放在业务仓库的 `tools/fitd/`，受审的契约、计划和实际清单放在本地 `private/`。从**业务仓库根目录**执行下列命令。示意路径应替换为真实位置；工具不会自动暂存文件。

```sh
python tools/fitd/fitd.py audit private/contract.json private/review.json --baseline private/approved.json --staged
```

该模式只读 `git diff --cached` 的路径，比较实际暂存集合与 `files` 是否一致；重命名按新旧两个路径核对。空暂存区不通过。它不检查文件内容、增删类型、未暂存和未跟踪文件，也不识别同文件内未申报的符号；须另行查看完整差异。不要为让检查通过而丢弃其他人的工作。若计划或契约能被实现者自行替换，检查不具备审批效力；请保留独立审阅的基线。

**退出码**：`0` 对应所选检查的一致性；`1` 清单不一致或验收状态不足；`2` 输入、用法或环境错误。不执行产品命令，不验签，不推断产品行为，不自动提交。验收状态是声明，不能替代可复现的运行证据。
