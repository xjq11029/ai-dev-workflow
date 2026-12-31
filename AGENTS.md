# FITD Kit 维护入口

先读 [README](README.md)。这里维护的是功能追踪方法与离线检查工具，不是任务管理应用。

- [WORKFLOW.md](WORKFLOW.md) 用 F-003 串起设计、评审和验收；[PROMPTS.md](PROMPTS.md) 供使用者分阶段复制。
- [CONTRACT.md](CONTRACT.md) 定义契约和清单格式。格式变更时同步验证逻辑、样例、说明与反例测试。
- `fitd.py` 读取本地 JSON，验证引用、比较当前功能与清单，可只读对照 Git 暂存路径。
- `fitd_views.py` 从契约生成独立 SVG，不使用网络资源或可执行脚本。不要手改生成图。
- `template.json` 是最小纯前端实例；`example.json` 是虚构的 Vue + Express 设计，不承诺存在其中的产品源码。
- `plan.json`、`review.json` 和 `overreach.json` 分别演示计划、模拟交付、越界反例。模拟 pass 不是实测结果。

在本目录运行：

```sh
python -B -m unittest -v test_fitd
python fitd.py check example.json
python fitd.py audit example.json review.json --baseline plan.json
python fitd.py audit example.json overreach.json --plan
```

最后一条应返回 1，指出多出的提醒接口、函数、字段和缺失的验收编号。没有 Git 时跳过暂存区集成测试。

更新示例时按 [命令参考](CONTRACT.md) 重新生成两幅图到新路径，检查可读性后替换旧图。测试会比对生成结果。
只用虚构数据。不要把业务项目、环境配置、审查截屏、个人身份或真实运行日志加入发布内容。
