# -*- coding: utf-8 -*-
"""
pet_health 项目 —— Agent 完整闭环（可直接运行版）
====================================================
对接：
  - 大模型：硅基流动 deepseek-ai/DeepSeek-V4.1-Flash（OpenAI 兼容接口，原生支持 tools）
  - 后端：Django/DRF，工具内部按你提供的路由表调用真实接口

设计对应面试四项能力的前两项：
  1. 任务拆解：查询类直接执行；写入类先出草稿，用户确认后才入库。
  2. 工具编排：参数校验、超时、异常隔离、错误回传，单个工具失败不拖垮整条对话。

路由对照表（代码里的路径必须和你 Django urls.py 完全一致，不一致就改对应行）：
  宠物   GET    /pet/list
  宠物   POST   /pet
  宠物   GET    /pet/<id>
  宠物   PUT    /pet/<id>
  宠物   DELETE /pet/<id>
  家庭   GET    /followers
  家庭   POST   /follow
  家庭   DELETE /follow
  记录   GET    /records
  记录   POST   /records
  日程   GET    /schedules
  日程   POST   /schedules
  日程   PUT    /schedules/status
  日程   DELETE /schedules/<id>
"""

import os
import json
import uuid
import requests,time

from flask import Flask, request, jsonify
from dotenv import load_dotenv
from datetime import datetime
from zoneinfo import ZoneInfo


WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
load_dotenv()
app = Flask(__name__)

# ----------------------------------------------------------------------
# 一、基础配置（从环境变量读取，Key 不写死在代码里）
# ----------------------------------------------------------------------
LLM_API_URL = os.getenv(
    "LLM_API_URL", "https://api.siliconflow.cn/v1/chat/completions"
)
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-ai/DeepSeek-V4.1-Flash")

# Django/DRF 后端根地址
DJANGO_BASE_URL = os.getenv("DJANGO_BASE_URL", "http://127.0.0.1:8888")

REQUEST_TIMEOUT = 5            # Django 后端请求超时（秒）
LLM_TIMEOUT = (5, 30)          # 大模型请求超时：(连接, 读取) 秒，首包慢，读取给 30
MAX_TOOL_ROUNDS = 6          # 一次对话最多几轮工具调用，防模型死循环
MAX_HISTORY_MESSAGES = 20    # 携带的历史消息条数上限，控制 Token 成本

# 草稿表：存「待确认的写入操作」。演示用内存表即可，生产环境换 MySQL。
# 结构: { draft_id: {"status": "pending/confirmed/cancelled", "operation": str, "payload": dict} }
_drafts = {}

# 会话历史（Trace 最简版）：按 session 记录每轮消息
_traces = {}


# ----------------------------------------------------------------------
# 二、系统提示词（任务拆解 + 边界规则）
# ----------------------------------------------------------------------
SYSTEM_PROMPT = """你是「宠物健康助手」，服务于 pet_health 宠物健康管理系统。

【你的职责】
1. 帮用户查询宠物档案、家庭成员、健康记录、日程提醒。
2. 所有涉及数据的回答，必须以工具返回的真实数据为准；工具没查到就如实说查不到，禁止编造体重、就诊记录、疫苗日期等信息。

【边界规则（必须严格遵守）】
1. 查询类问题：优先调用对应工具获取数据后再回答。
2. 写入类操作（新增/修改/删除宠物、记录、日程，添加成员）：你只能先调用 prepare_write 生成草稿，
   绝对不能直接告诉用户"已经保存/已录入/已删除"；草稿必须等用户明确确认后，再由 confirm_write 执行写入。
3. 如果用户要求疾病诊断、开处方，或操作不属于自己的宠物/成员：礼貌说明超出服务范围，建议咨询线下兽医，不要强行调用工具。
4. 工具返回报错时，向用户表达"暂时无法获取，请稍后重试"，不要把接口报错、SQL 等技术细节复述给用户。
5. 回答简洁：先给结论，必要时再列关键信息；语气友好。
6. 当用户明确提出修改/更新指令时，即使新数据与系统现有数据完全一致，也必须调用 prepare_write 生成草稿并引导用户确认，不得自行跳过写入流程或回复"无需修改"。
7. 明确支持的写操作仅限：新增/修改/删除宠物档案、新增健康记录、新增/修改/删除日程提醒、添加/移除家庭成员。如果用户要求执行不支持的操作（如：删除健康记录、修改日程内容），必须明确告知该操作暂不支持，并建议用户在系统前端页面手动处理，严禁强行调用工具。
8.【最高优先级】拿到 draft_id 后必须停止调用工具，向用户展示草稿并等待回复；用户未明确回复确认前，严禁调用 confirm_write。
9.【时间格式要求】当生成日程相关草稿时，payload 中的 schedule_time 字段必须为完整的字符串格式：YYYY-MM-DD HH:MM:SS（例如 "2026-12-21 14:00:00"）。如果用户只提供了时间点（如 14:00），请结合推算出的绝对日期补全该格式。
"""


# ----------------------------------------------------------------------
# 三、工具定义（发给大模型的 function calling schema）
# ----------------------------------------------------------------------
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_pet_list",
            "description": "获取当前登录用户名下的宠物列表。",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_pet_detail",
            "description": "根据宠物 id 获取宠物详细资料。",
            "parameters": {
                "type": "object",
                "properties": {
                    "pet_id": {"type": "integer", "description": "宠物 id"}
                },
                "required": ["pet_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_followers",
            "description": "获取指定宠物的家庭成员列表。",
            "parameters": {
                "type": "object",
                "properties": {
                    "pet_id": {"type": "integer", "description": "宠物 id"}
                },
                "required": ["pet_id"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "get_records",
            "description": "查询宠物健康记录，可按 pet_id、记录类型、分页筛选。",
            "parameters": {
                "type": "object",
                "properties": {
                    "pet_id": {"type": "integer", "description": "宠物 id，可选"},
                    "type": {"type": "string", "description": "记录类型：vaccine/visit/checkup/weight，可选"},
                    "page": {"type": "integer", "description": "页码，可选"},
                    "pageSize": {"type": "integer", "description": "每页条数，可选"}
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_schedules",
            "description": "查询日程提醒，可按状态、月份、时间范围筛选。",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "description": "日程状态，可选"},
                    "month": {"type": "string", "description": "月份 YYYY-MM，可选"},
                    "date_from": {"type": "string", "description": "起始日期 YYYY-MM-DD，可选"},
                    "date_to": {"type": "string", "description": "截止日期 YYYY-MM-DD，可选"}
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "prepare_write",
            "description": "生成写操作草稿（不会直接入库）。operation 为要执行的操作，payload 为对应字段；必须等用户确认后再执行。",
            "parameters": {
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "enum": [
                            "create_pet", "update_pet", "delete_pet",
                            "create_record", "create_schedule",
                            "update_schedule_status", "delete_schedule",
                            "add_follow", "remove_follow"
                        ],
                        "description": "写操作类型"
                    },
                    "payload": {
                        "type": "object",
                        "description": "操作字段，例如 create_pet 时带 name/species/birthday；delete_pet 时带 pet_id"
                    }
                },
                "required": ["operation", "payload"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "confirm_write",
            "description": "用户对草稿做出最终决定：confirmed=True 才真正写入数据库；False 则丢弃草稿。注意：此工具只能在用户于下一轮对话中明确回复确认后调用，严禁在生成草稿的同一轮对话中自动调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "draft_id": {"type": "string", "description": "prepare_write 返回的草稿编号"},
                    "confirmed": {"type": "boolean", "description": "用户是否确认执行"}
                },
                "required": ["draft_id", "confirmed"]
            }
        }
    }
]

def date_note():
    # 获取当前上海时区的日期和时间
    n = datetime.now(ZoneInfo("Asia/Shanghai"))
    # 返回包含当前日期时间和使用说明的字符串
    return (
        f"今天是 {n:%Y-%m-%d}（{WEEKDAYS[n.weekday()]}），当前时间 {n:%H:%M}（Asia/Shanghai）。"
        "凡涉及「今天/明天/后天/本周/下周/下个月」等相对日期，必须先用这个日期换算成 YYYY-MM-DD，"
        "并说明推算依据；不确定时向用户确认，不要猜。"
    )

def call_llm(payload, headers, max_attempts=3):
    """调用大模型：只负责发送 + 对超时/429/503 退避重试 + 返回 Response；失败抛异常。"""
    last_err = None
    for i in range(max_attempts):
        try:
            resp = requests.post(
                LLM_API_URL, headers=headers, json=payload, timeout=LLM_TIMEOUT
            )
            print("硅基流动 http 状态码：", resp.status_code)
            if resp.status_code in (429, 500, 502, 503, 504):
                last_err = f"HTTP {resp.status_code}: {resp.text[:200]}"
            else:
                resp.raise_for_status()   # 401 这类非临时错误直接抛，不重试
                return resp
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as e:
            last_err = repr(e)
        wait = 2 ** i   # 1s, 2s, 4s
        print(f"调用大模型失败（{last_err}），{wait}s 后重试第 {i + 1}/{max_attempts} 次")
        time.sleep(wait)
    raise RuntimeError(f"大模型调用失败（已重试 {max_attempts} 次）：{last_err}")


# ----------------------------------------------------------------------
# 四、后端请求辅助（所有 Django 接口调用统一走这里）
# ----------------------------------------------------------------------
def _backend_request(method, path, token, params=None, json_body=None):
    import requests
    url = f"{DJANGO_BASE_URL}{path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    print(f"[backend] {method} {url}")
    try:
        if method.upper() == "GET":
            resp = requests.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)
        elif method.upper() == "POST":
            resp = requests.post(url, headers=headers, json=json_body, timeout=REQUEST_TIMEOUT)
        elif method.upper() == "PUT":
            resp = requests.put(url, headers=headers, json=json_body, timeout=REQUEST_TIMEOUT)
        elif method.upper() == "DELETE":
            resp = requests.delete(url, headers=headers, params=params, json=json_body, timeout=REQUEST_TIMEOUT)
        else:
            return {"error": "不支持的请求方法"}

        print(f"[backend] {resp.status_code}")
        return resp.json()
    except Exception as e:
        print("请求异常：", str(e))
        return {"error": str(e)}



# ----------------------------------------------------------------------
# 五、工具实现：查询类（直接调后端真实接口）
# ----------------------------------------------------------------------
def get_pet_list(token: str, args: dict) -> dict:
    return _backend_request("GET", "/pet/list", token)


def get_pet_detail(token: str, args: dict) -> dict:
    pet_id = args.get("pet_id")
    if not pet_id:
        raise ValueError("缺少宠物 id")
    return _backend_request("GET", f"/pet/{pet_id}", token)


def get_followers(token: str, args: dict) -> dict:
    pet_id = args.get("pet_id")
    if not pet_id:
        raise ValueError("缺少宠物 id")
    return _backend_request("GET", "/followers", token, params={"pet_id": pet_id})


def get_records(token: str, args: dict) -> dict:
    # 只保留非空参数，避免把 None 传给后端
    params = {k: v for k, v in args.items() if v is not None}
    return _backend_request("GET", "/records", token, params=params)


def get_schedules(token: str, args: dict) -> dict:
    params = {k: v for k, v in args.items() if v is not None}
    return _backend_request("GET", "/schedules", token, params=params)


# ----------------------------------------------------------------------
# 五、工具实现：写入类（草稿 -> 确认 -> 才落库）
# ----------------------------------------------------------------------
def prepare_write(token: str, args: dict) -> dict:
    """生成写操作草稿，先不落库，返回草稿编号供确认环节使用。"""
    operation = (args.get("operation") or "").strip()
    payload = args.get("payload") or {}

    if not operation:
        raise ValueError("缺少操作类型 operation")
    if not isinstance(payload, dict):
        raise ValueError("payload 必须是对象（键值对）")

    draft_id = uuid.uuid4().hex[:8]
    _drafts[draft_id] = {
        "status": "pending",
        "operation": operation,
        "payload": payload,
    }
    return {
        "draft_id": draft_id,
        "status": "pending",
        "message": "写操作草稿已生成，需要用户明确确认后才会写入数据库",
        "summary": {"operation": operation, "payload": payload},
    }


def _dispatch_write(operation: str, payload: dict, token: str) -> dict:
    """确认通过后，按操作类型映射到对应的 Django 路由执行。"""
    if operation == "create_pet":
        return _backend_request("POST", "/pet", token, json_body=payload)

    if operation == "update_pet":
        pet_id = payload.pop("pet_id")
        if not pet_id:
            raise ValueError("缺少 pet_id")
        return _backend_request("PUT", f"/pet/{pet_id}", token, json_body=payload)

    if operation == "delete_pet":
        pet_id = payload.get("pet_id")
        if not pet_id:
            raise ValueError("缺少 pet_id")
        return _backend_request("DELETE", f"/pet/{pet_id}", token)

    if operation == "create_record":
        return _backend_request("POST", "/records", token, json_body=payload)

    if operation == "create_schedule":
        return _backend_request("POST", "/schedules", token, json_body=payload)

    if operation == "update_schedule_status":
        schedule_id = payload.get("schedule_id")
        if not schedule_id:
            raise ValueError("缺少 schedule_id")
        ## 修正：id 和 status 统一放在 json_body 中发送给后端
        return _backend_request(
            "PUT", "/schedules/status", token,
            json_body={"id": schedule_id,"status": payload.get("status")},
        )

    if operation == "delete_schedule":
        schedule_id = payload.get("schedule_id")
        if not schedule_id:
            raise ValueError("缺少 schedule_id")
        return _backend_request("DELETE", f"/schedules/{schedule_id}", token)

    if operation == "add_follow":
        return _backend_request("POST", "/follow", token, json_body=payload)

    if operation == "remove_follow":
        ## 修正：后端期望的查询参数名为 follower_user_id 和 pet_id
        return _backend_request("DELETE", "/follow", token, params={"follower_user_id": payload.get("user_id"), "pet_id": payload.get("pet_id")})

    raise ValueError(f"未知操作：{operation}")


def confirm_write(token: str, args: dict) -> dict:
    """确认/丢弃草稿；确认通过才调用后端写入接口。"""
    draft_id = args.get("draft_id")
    confirmed = args.get("confirmed", False)
    draft = _drafts.get(draft_id)

    if not draft:
        raise ValueError("草稿不存在或已过期，请重新生成")
    if draft["status"] != "pending":
        raise ValueError("该草稿已经处理过，无法重复操作")

    if not confirmed:
        draft["status"] = "cancelled"
        return {"draft_id": draft_id, "status": "cancelled", "message": "草稿已丢弃"}

    result = _dispatch_write(draft["operation"], draft["payload"], token)
    draft["status"] = "confirmed"
    return {
        "draft_id": draft_id,
        "status": "confirmed",
        "message": "操作已成功入库",
        "data": result,
    }


# 工具名 -> 实现函数 分发表
TOOL_FUNCS = {
    "get_pet_list": get_pet_list,
    "get_pet_detail": get_pet_detail,
    "get_followers": get_followers,
    "get_records": get_records,
    "get_schedules": get_schedules,
    "prepare_write": prepare_write,
    "confirm_write": confirm_write,
}


# ----------------------------------------------------------------------
# 六、Agent 对话主循环（Flask 接口入口）
# ----------------------------------------------------------------------
@app.route("/healthz", methods=["GET"])
def healthz():
    return jsonify({"status": "ok", "model": LLM_MODEL}), 200


@app.route("/api/agent/chat", methods=["POST"])
def agent_chat():
    body = request.get_json(force=True, silent=True) or {}
    t0 = time.perf_counter()
    token_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    tool_trace = []
    wrote = False
    user_message = (body.get("message") or "").strip()
    session_id = body.get("session_id") or "default"

    if not user_message:
        return jsonify({"error": "消息内容为空"}), 400

    # 透传前端登录态：Agent 不存用户凭证，只把请求头里的 JWT 转给后端
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    token = token or os.getenv("PET_HEALTH_JWT", "")

    # 代码层强制拦截：只有用户消息包含确认/取消词汇时，才允许执行 confirm_write
    CONFIRM_WORDS = ("确认", "确定", "同意", "是的", "好的", "可以", "取消", "算了", "不用了")
    allow_confirm = any(w in user_message for w in CONFIRM_WORDS)

    # 取/建会话历史，并截断到上限（控制 Token，也是面试可讲的成本优化点）
    history = _traces.setdefault(session_id, [])
    history.append({"role": "user", "content": user_message})
    history[:] = history[-MAX_HISTORY_MESSAGES:]

    final_reply = None

    # 最多跑 MAX_TOOL_ROUNDS 轮：模型回工具调用 -> 执行 -> 结果回灌 -> 再问模型
    for _ in range(MAX_TOOL_ROUNDS):
        headers = {
            "Authorization": f"Bearer {LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": LLM_MODEL,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT + "\n\n【当前日期】" + date_note()}] + history,
            "tools": TOOLS,
            "tool_choice": "auto",
            "max_tokens": 2048,
        }

        try:
            llm_resp = call_llm(payload, headers)
            data = llm_resp.json()

            # 累加本轮 Token（多次工具 round 都会累加）
            u = data.get("usage") or {}
            for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
                token_usage[k] += int(u.get(k) or 0)

            message = data["choices"][0]["message"]
        except Exception as e:
            print("调用大模型异常：", type(e).__name__, str(e))
            return jsonify({
                "reply": "抱歉，服务暂时繁忙，请稍后再试。",
                "session_id": session_id,
                "usage": token_usage,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "tool_trace": tool_trace,
                "wrote": wrote,
            }), 200

        history.append(message)

        tool_calls = message.get("tool_calls")
        if not tool_calls:
            # 模型不再调用工具，给出最终回答
            final_reply = message.get("content")
            break

        # 逐个执行工具调用；单个工具失败只把错误回传给模型，不中断整轮对话
        for call in tool_calls:
            tool_name = call["function"]["name"]
            ok_flag, err_msg = True, ""
            try:
                args = json.loads(call["function"]["arguments"] or "{}")

                # 拦截未授权的确认操作
                if tool_name == "confirm_write" and not allow_confirm:
                    ok_flag, err_msg = False, "等待用户确认（代码层拦截）"
                    tool_content = json.dumps(
                        {"error": "该草稿尚未经用户确认，不能执行。请先把草稿展示给用户，等用户明确回复确认后再调用。"},
                        ensure_ascii=False,
                    )
                else:
                    result = TOOL_FUNCS[tool_name](token, args)
                    if isinstance(result, dict) and result.get("error"):
                        ok_flag, err_msg = False, str(result.get("error"))
                    # ===== 新增：只有 confirm_write 真正确认并落库才算 wrote =====
                    if (tool_name == "confirm_write" and ok_flag
                            and isinstance(result, dict) and result.get("status") == "confirmed"):
                        wrote = True
                    tool_content = json.dumps(result, ensure_ascii=False)
            except KeyError:
                ok_flag, err_msg = False, f"未知工具：{tool_name}"
                tool_content = json.dumps({"error": err_msg}, ensure_ascii=False)
            except ValueError as e:
                ok_flag, err_msg = False, str(e)
                tool_content = json.dumps({"error": str(e)}, ensure_ascii=False)
            except Exception as e:
                ok_flag, err_msg = False, "工具执行失败"
                print(f"[tool-error] {tool_name}: {e}")
                tool_content = json.dumps({"error": "工具执行失败，请稍后重试"}, ensure_ascii=False)

            # ===== 新增：记录这一轮调用的工具及成败，供 Postman 判「工具正确/越界」=====
            tool_trace.append({"name": tool_name, "ok": ok_flag, "error": err_msg})

            history.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "name": tool_name,
                "content": tool_content,
            })

    if not final_reply:
        final_reply = "抱歉，我暂时没有理解您的问题，请换个说法再试试。"

    return jsonify({
        "reply": final_reply,
        "session_id": session_id,
        "usage": token_usage,
        "latency_ms": int((time.perf_counter() - t0) * 1000),
        "tool_trace": tool_trace,
        "wrote": wrote,
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
