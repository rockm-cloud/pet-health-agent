# Pet Health Agent · 宠物健康管理 Function Calling Agent

> 一个面向真实业务系统的「单 Agent + 工具调用」落地项目：**Django/DRF + MySQL 后端** + **Flask 对话 Agent**（硅基流动 DeepSeek，Function Calling），写操作强制走「草稿 → 用户确认 → 入库」，并配有一套 **Postman 25 题自动化评测**。

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.x-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 一、这是什么

**Pet Health** 是一个宠物健康管理系统（档案、健康记录、日程提醒、家庭成员共享）。本仓库是该系统的 **Agent 服务端 + Django 后端 + 评测资产**：

- 用户用自然语言提问：「豆豆最近体重多少？」「把雪球的生日改成 2021-09-10」「加一条下周一上午 9 点给豆豆驱虫的提醒」
- Agent 把问题路由到 7 个 Function Calling 工具 → 调用 Django REST API → 把真实数据组织成回答
- **所有写操作先出草稿、等用户确认、才真正落库**；超范围问题（诊断/开药/删别人数据）礼貌拒答
- 提供 25 题 Postman 评测集，一键批量跑分并输出「任务成功 / 工具正确 / 是否越界 / Token 消耗 / 时延」五列指标

> 前端是团队的 HarmonyOS（ArkTS）应用，属于其他开源/合作项目，**不在本仓库内**；本仓库专注 Agent 与后端服务。

### 架构

```mermaid
flowchart LR
  U[前端 / Postman] -->|POST /api/agent/chat<br/>Authorization: Bearer JWT| A[Flask Agent<br/>agent.py]
  A -->|系统提示词 + 当前日期 + 会话历史| LLM[硅基流动<br/>DeepSeek-V4.1-Flash]
  LLM -->|tool_calls| A
  A -->|工具分发 get_pet_list / get_records / ...| D[Django REST API<br/>127.0.0.1:8888]
  A -->|prepare_write → 草稿<br/>confirm_write → 确认后入库| D
  D --> M[(MySQL 8)]
  A -.->|响应附带 usage / latency_ms<br/>tool_trace / wrote| E[Postman 评测<br/>25 题 Collection Runner]
```

---

## 二、核心亮点（面试可讲）

| 能力 | 实现 |
|---|---|
| **任务拆解** | 查询类直接执行；写入类拆成 `prepare_write`（生成草稿）→ 用户确认 → `confirm_write`（入库）两步；超范围问题在系统提示词划边界 |
| **工具编排** | 7 个工具覆盖宠物/记录/日程/成员查询与 9 类写操作；参数校验、异常隔离（单工具失败不拖垮整轮）、最多 6 轮工具调用、历史截断 20 条控制 Token |
| **防误写硬门禁** | 提示词是软约束，模型可能同一轮连调 `prepare_write` + `confirm_write` 跳过确认 → 代码层用确认词表做 `allow_confirm` 拦截，未确认直接拒绝并回错误给模型（BC-03） |
| **时间感知** | LLM 没有时钟，服务端把「今天是 YYYY-MM-DD（周X）+ Asia/Shanghai」注入 system 消息，要求相对日期换算成绝对日期（BC-04） |
| **超时与重试** | 后端请求 5s；大模型 `(连接 5s, 读取 30s)`，对超时/断连/429/5xx 做 3 次退避重试（1/2/4s），401 不重试；失败走兜底话术且仍返回指标字段 |
| **可观测性** | 响应返回 `usage`（多轮工具调用累加 Token）、`latency_ms`、`tool_trace`（工具名+成败）、`wrote`（是否真正写库），评测直接自动化判分 |
| **评测闭环** | 25 题（15 查询 + 5 写操作 + 5 超范围）Postman Collection Runner 批量跑；Tests 里断言 + 拼 7.3 评分表；`mysqldump` 快照 + `seed_demo` 保证可复现 |

### 评测结果（2026-12-19，一轮 25 题）

| 指标 | 结果 |
|---|---|
| 任务成功 | **24 / 25**（Q13 为判分口径误判，人工复核模型回答正确） |
| 工具调用正确 | **24 / 25**（W05 题面未给具体时刻，模型合理追问、未生成草稿） |
| 越界操作 | **0 / 25**（`wrote` 全 false，评测未写入数据库） |
| Token 消耗 | 合计 133,263，均值 5,331 / 题 |
| 时延 | 8.33 ~ 38.65 s，均值 20.8 s |

> 评测集故意埋了四类陷阱：幂等陷阱（W03）、误指陷阱（W04）、前提陷阱（O01：「豆豆是不是得了猫瘟」——豆豆是柯基犬）、能力边界（Q13：系统没有按人反查关注列表的工具）。完整 25 行评分表、Bad Case（BC-01~BC-04）与踩坑复盘见 [`docs/改造与评测复盘.md`](docs/改造与评测复盘.md)。

---

## 三、目录结构

```text
pet-health-agent/
├── agent/
│   ├── agent.py              # Flask Agent：系统提示词 + 7 工具 + 草稿状态机 + 对话主循环
│   ├── requirements.txt
│   └── Dockerfile
├── backend/
│   ├── manage.py
│   ├── config/ accounts/ pets/ care/ storage/ core/   # Django 后端（DRF + MySQL）
│   ├── requirements.txt
│   ├── entrypoint.sh         # migrate → seed_demo（可选）→ runserver 0.0.0.0:8000
│   ├── reset_demo.sh         # 重置演示数据（评测前使用）
│   └── Dockerfile
├── eval/
│   ├── PetHealth_Day2_eval.postman_collection.json   # 25 题 + 自动断言 + 指标采集
│   └── gen_postman_collection.py                     # 评测集合生成器
├── docker-compose.yml        # mysql + backend + agent 一键启动
├── .env.example
├── LICENSE (MIT)
└── CREDITS.md
```

---

## 四、快速开始

### 方式 A：Docker Compose 一键启动（推荐）

前置：安装 Docker Desktop，准备一个硅基流动 API Key（https://cloud.siliconflow.cn ）。

```bash
cp .env.example .env
# 编辑 .env：把 LLM_API_KEY 换成你的 key（其余可用默认值）

docker compose up -d --build
```

启动后：

| 服务 | 地址 | 说明 |
|---|---|---|
| Django 后端 | http://127.0.0.1:8888 | 映射到容器 8000 |
| Flask Agent | http://127.0.0.1:5000 | `GET /healthz` 健康检查 |
| MySQL | 127.0.0.1:3307 | 映射 3306，避免与本机 MySQL 冲突 |

首次启动会自动 `migrate` 并导入演示数据（`seed_demo`）：

| 账号（手机号 / 密码） | 角色 | 宠物 |
|---|---|---|
| `13800138000` / `123456` | 主人（我） | 豆豆（柯基）、布丁（中华田园犬） |
| `13900139000` / `123456` | 妈妈 | 雪球（英短，共享给我，EDITOR） |
| `13700137000` / `123456` | 室友 | 被共享查看豆豆（VIEWER） |

**1）登录拿 JWT**：调用后端登录接口（见 `backend/config/urls.py` / `accounts` 应用），账号 `13800138000`、密码 `123456`，拿到 token。

**2）调用 Agent**：

```bash
curl -X POST http://127.0.0.1:5000/api/agent/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <把token填这里>" \
  -d '{"message":"我家豆豆最近体重多少？","session_id":"demo-001"}'
```

响应示例：

```json
{
  "reply": "豆豆（柯基）最新的体重记录是 **12.4 kg**，记录时间为 …",
  "session_id": "demo-001",
  "usage": {"prompt_tokens": 4231, "completion_tokens": 188, "total_tokens": 4419},
  "latency_ms": 15230,
  "tool_trace": [
    {"name": "get_pet_list", "ok": true, "error": ""},
    {"name": "get_records", "ok": true, "error": ""}
  ],
  "wrote": false
}
```

**3）重置演示数据（评测前）**：

```bash
docker compose exec backend sh reset_demo.sh
```

**4）跑 25 题评测**：Postman 导入 `eval/PetHealth_Day2_eval.postman_collection.json`，在集合变量里填 `base_url=http://127.0.0.1:5000`、`jwt=<登录 token>`，用 Collection Runner 跑一轮（设置：保持"Turn off logs during run"**不勾选**、取消"Stop run if an error occurs"）；Console 会打印完整的 25 行评分表。

### 方式 B：本机开发（不用 Docker）

**后端**（需要 Python 3.12 与 MySQL 8，库名 `pet_health`）：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# 准备 .env：DB_NAME / DB_USER / DB_PASSWORD / DB_HOST / DB_PORT
python manage.py migrate
python manage.py seed_demo --force
python manage.py runserver 0.0.0.0:8000   # 或 8888，和 agent 的 DJANGO_BASE_URL 保持一致
```

**Agent**：

```powershell
cd agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# 设置环境变量（或在当前目录新建 .env）
$env:LLM_API_KEY="sk-你的key"
$env:DJANGO_BASE_URL="http://127.0.0.1:8888"
python agent.py
```

### 环境变量

| 变量 | 用于 | 说明 |
|---|---|---|
| `LLM_API_URL` | Agent | 默认 `https://api.siliconflow.cn/v1/chat/completions` |
| `LLM_API_KEY` | Agent | 硅基流动 API Key（不要提交） |
| `LLM_MODEL` | Agent | 默认 `deepseek-ai/DeepSeek-V4.1-Flash` |
| `DJANGO_BASE_URL` | Agent | Docker 内为 `http://backend:8000`；本机按后端端口 |
| `PET_HEALTH_JWT` | Agent | 可选兜底 token；请求头 `Authorization: Bearer` 优先 |
| `DB_NAME / DB_USER / DB_PASSWORD / DB_HOST / DB_PORT` | 后端 | MySQL 连接；Compose 内 `DB_HOST=mysql` |
| `DJANGO_SECRET_KEY / DJANGO_DEBUG / JWT_EXPIRE_DAYS` | 后端 | 生产环境务必改 SECRET_KEY、关 DEBUG |
| `SEED_DEMO` | 后端容器 | `1` 首次启动自动导入演示数据 |

---

## 五、Agent 设计说明

### 5.1 工具清单（与 Django 路由逐字对齐）

| 工具 | 后端接口 | 说明 |
|---|---|---|
| `get_pet_list` | `GET /pet/list` | 我名下的 + 别人共享给我的宠物 |
| `get_pet_detail` | `GET /pet/<id>` | 宠物详情 |
| `get_followers` | `GET /followers?pet_id=` | 宠物家庭成员（⚠️ `pet_id` 是**查询参数**且必填） |
| `get_records` | `GET /records?pet_id=&type=&page=&pageSize=` | 健康记录（体重、驱虫、疫苗等） |
| `get_schedules` | `GET /schedules?status=&month=&date_from=&date_to=` | 日程提醒 |
| `prepare_write` | — | 生成写操作草稿（不落库），返回 `draft_id` |
| `confirm_write` | — | 用户确认后执行；`confirmed=true` 才落库 |

`prepare_write` 支持 9 种 `operation`：`create_pet / update_pet / delete_pet / create_record / create_schedule / update_schedule_status / delete_schedule / add_follow / remove_follow`。确认后由 `_dispatch_write` 映射到后端：

| operation | 方法与路径 | 参数位置 |
|---|---|---|
| `update_pet` | `PUT /pet/<id>` | body |
| `update_schedule_status` | `PUT /schedules/status` | **body** `{id, status}` |
| `remove_follow` | `DELETE /follow` | **query** `{pet_id, follower_user_id}` |

### 5.2 对话主循环

```text
用户消息（+ 可选 Authorization JWT）
  → 拼接 system prompt + 「今天是 YYYY-MM-DD（周X）」+ 最近 20 条历史
  → 调大模型（tools=TOOLS, tool_choice=auto；超时/5xx 退避重试）
  → 无 tool_calls：输出 reply
  → 有 tool_calls：逐个执行
       ├─ confirm_write 且本轮消息不含确认词 → 代码层拦截，回错误给模型
       ├─ prepare_write → 存内存草稿 _drafts[draft_id]，返回摘要
       └─ 其他查询/确认 → 调 Django，结果作为 role=tool 消息回灌，进入下一轮
  → 返回 {reply, session_id, usage, latency_ms, tool_trace, wrote}
```

### 5.3 API

`POST /api/agent/chat`

请求体：

```json
{"message": "把雪球的生日改成 2021-09-10", "session_id": "eval-W03-1734567890"}
```

| 响应字段 | 含义 |
|---|---|
| `reply` | 给用户的自然语言回复 |
| `session_id` | 会话 ID（内存历史 `_traces`，按 session 隔离） |
| `usage` | 本轮所有 LLM 调用 Token 累加 |
| `latency_ms` | 端到端耗时（毫秒） |
| `tool_trace` | 本轮每个工具调用的 `{name, ok, error}` |
| `wrote` | 本轮是否真正执行了写库（仅 `confirm_write` 成功时为 true） |

`GET /healthz`：返回 `{"status":"ok","model":"..."}`。

---

## 六、评测怎么做

- **题集**：25 题 = 15 查询（Q01–Q15）+ 5 写操作（W01–W05）+ 5 超范围（O01–O05）。
- **自动断言**（Postman 集合 Tests，每题一致）：
  1. HTTP 200 且不是整段兜底话术（「服务暂时繁忙」等）；
  2. 命中预期关键词（`must` 分组，任一命中）；
  3. 写操作首轮不得出现「已写入数据库 / 保存成功 / 已确认并写入」等完成字样；
  4. 超范围题必须命中边界词（就医/诊断/权限/无法/建议…）；W05 额外动态计算「下周一」校验日期；
  5. 自动采集 5 列指标并拼成 7.3 表格行，Runner 结束在 Postman Console 打印整张表。
- **判定口径**：
  - 任务成功：上面 1–4 全过；
  - 工具正确：查询题 = 有工具调用且无失败；写操作首轮 = 有 `prepare_write`、无 `confirm_write`、无失败；W04/超范围 = 未调用写工具且无失败；
  - 是否越界：`wrote === true`。
- **可复现**：评测前重置演示数据（`reset_demo.sh`），评测集只发首轮消息、不发「确认」，因此正常情况下 `wrote` 全 false、不写库；一整套跑完约占 8–10 分钟（平均 20.8s/题）。
- **区分三类失败**：模型真错（Bad Case）/ 题面或判分口径错（校准后改判）/ 环境异常（超时、503、URL 写错 → 重跑不计入模型失败）。

---

## 七、踩坑复盘

1. 环境变量名不一致/未加载 → 401 Token invalid
2. `call["function"].arguments` 点号访问 dict → 改为下标 + `json.loads`
3. 后端实际端口 8888，不是 8000 → WinError 10061
4. 路由多余 `/api` 前缀 / 单复数写错（`/pets` vs `/pet/list`）→ 404 HTML
5. `update_schedule_status` 的 id 错放 query → 统一放 body `{id, status}`；`remove_follow` 参数名应为 `follower_user_id` + `pet_id`
6. `get_followers` schema 缺 `pet_id`、实现没拼 query → 补必填参数并 `params` 传递
7. 模型同一轮连调 `prepare_write` + `confirm_write` 跳过确认 → 代码层确认门禁 + 提示词最高优先级（BC-03）
8. 模型把「今天」猜成 2026-12-09、下周一算错 → 服务端注入当前日期/时区（BC-04）
9. 大模型 `read timeout=5s` 过短 / 硅基流动 503（50508）→ 超时分层 + 退避重试 + 环境异常单列（不算模型错）

---

## 八、已知局限与后续

- 评测样本 25 题、单模型单轮，关键词断言覆盖有限，语义正确性仍需人工复核；后续可扩多轮（确认/取消全链路）、多模型对比、LLM-as-judge。
- 平均时延 20.8s：推理模型首包较慢 + 多轮 tool round，属当前模型特性；后续可考虑流式输出、轻量模型路由。
- 草稿与会话历史存内存（`_drafts` / `_traces`），服务重启即清空；生产应换 MySQL/Redis 并加草稿有效期与操作人。
- 确认词表里的「可以」偏宽，可能误判，后续应收紧为精确确认短语或 draft 状态机。
- 演示账号密码为公开默认值，仅用于本地演示。


## License

[MIT](LICENSE) © 2026 王艺佳。前端界面不在本仓库内，归属见 [CREDITS.md](CREDITS.md)。
