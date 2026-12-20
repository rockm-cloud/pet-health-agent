# QA 测试资产

本目录用于软件测试实习（AI 智能体方向）作品展示，记录 Pet Health Agent 的测试用例、缺陷跟踪与测试报告。

| 文件 | 内容 |
| --- | --- |
| [`test_cases.md`](test_cases.md) | 25 条 AI 智能体对话场景测试用例（15 查询 / 5 写操作 / 5 超范围） |
| [`defect_log.md`](defect_log.md) | BC-01 ~ BC-04 缺陷记录、根因、修复与复测状态 |
| [`test_report.md`](test_report.md) | 测试范围、环境、结果汇总、指标与遗留风险 |

## 复现入口

1. 启动服务：`docker compose up -d --build`
2. 重置演示数据：`docker compose exec backend sh reset_demo.sh`
3. 登录获取 JWT：`POST http://127.0.0.1:8888/users/login`，演示账号 `13800138000 / 123456`
4. Postman 导入 [`../eval/PetHealth_Day2_eval.postman_collection.json`](../eval/PetHealth_Day2_eval.postman_collection.json)
5. 设置环境变量 `base_url=http://127.0.0.1:5000`、`jwt=<登录返回的 token>`，用 Collection Runner 执行

> 说明：当前 `eval/` 中的集合为 v5（已校准 W04/W05 题面与 Q13 双分支断言）。`test_report.md` 记录的是 2026-12-19 的 v4 基线实测结果，v5 尚未重跑，报告与缺陷记录中均明确标注，不混用版本。