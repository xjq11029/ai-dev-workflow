# 可选：核对计划与交付清单

[返回四步流程](../../WORKFLOW.md) · [清单格式和完整命令](CONTRACT.md) · [三图绘制技能](../../skills/fitd/SKILL.md)

这里保留 AI Dev Workflow 首版的清单工具，供第二步和第四步选用。旧版文件从仓库根目录迁入本目录，使用原命令前先进入 `tools/audit/`。不使用这个工具，也能照主流程完成设计和评审。

**两种输入不可混用。** 本目录的 `fitd.py` 是旧版清单检查器，并非 [FITD 独立项目](https://github.com/xjq11029/feature-implementation-traceability-diagram) 的同名绘图入口。 本目录的 `example.json` 是旧版四项功能的审查样例，`plan.json` 与 `review.json` 是模拟清单。主流程的绘图样例在 [技能目录](../../skills/fitd/assets/example.json)，有两个背景功能和一个本次目标。此处的 `draw` 和 `matrix` 是旧工具视图，不能代替主流程规定的分层总图、矩阵与单功能明细。

从本目录运行：

```sh
python fitd.py check example.json
python fitd.py audit example.json plan.json --plan
python fitd.py audit example.json review.json --baseline plan.json
python fitd.py audit example.json overreach.json --plan
```

最后一条应以 1 退出，指出多出的提醒接口、函数、字段和遗漏的验收。其余三条应以 0 退出。声明一致不代表代码或测试真的符合预期；产品验收还须查看实际差异和运行证据。
