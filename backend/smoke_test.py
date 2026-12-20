# -*- coding: utf-8 -*-
"""后端契约冒烟测试：只依赖标准库，覆盖前端实际调用的全部端点。

用法：先启动服务，再执行
    python smoke_test.py                 # 默认 127.0.0.1:8888
    python smoke_test.py 127.0.0.1:8889  # 指定地址
"""
import base64
import datetime
import json
import random
import sys
import urllib.error
import urllib.request

BASE = 'http://' + (sys.argv[1] if len(sys.argv) > 1 else '127.0.0.1:8888')
results = []


def call(method, path, body=None, token=None, raw=False):
    headers = {}
    data = None
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    if token:
        headers['authorization'] = token
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            payload = resp.read()
            if raw:
                return resp.status, payload, resp.headers.get('Content-Type')
            return resp.status, json.loads(payload.decode('utf-8')), None
    except urllib.error.HTTPError as exc:
        payload = exc.read()
        if raw:
            return exc.code, payload, exc.headers.get('Content-Type')
        try:
            return exc.code, json.loads(payload.decode('utf-8')), None
        except Exception:
            return exc.code, {'raw': payload[:200]}, None


def check(name, cond, detail=''):
    results.append((name, bool(cond)))
    print('%s %s %s' % ('PASS' if cond else 'FAIL', name, '' if cond else detail))


# 1. 登录
status, body, _ = call('POST', '/users/login', {'phone': '13800138000', 'password': '123456'})
check('登录 HTTP 200', status == 200, str(status))
check('登录 code=200', body.get('code') == 200, str(body))
token = (body.get('data') or {}).get('token')
check('返回 token', bool(token))
user = (body.get('data') or {}).get('user') or {}
check('登录返回 avatar_url/create_time', 'avatar_url' in user and 'create_time' in user, str(user))

# 2. 未登录 -> HTTP200 + code401（前端靠这个跳登录页）
status, body, _ = call('GET', '/pet/list')
check('未登录 HTTP 200', status == 200, str(status))
check('未登录 code=401', body.get('code') == 401, str(body))

# 3. 用户信息
status, body, _ = call('GET', '/users/user-info', token=token)
check('user-info 昵称', (body.get('data') or {}).get('nickname') == '铲屎官', str(body))
check('user-info 头像相对路径', (body.get('data') or {}).get('avatar_url') == '/img/seeddemo.png', str(body))

# 4. 宠物列表：数组 + is_shared 0/1 + permission
status, body, _ = call('GET', '/pet/list', token=token)
pets = body.get('data') or []
check('pet/list 是数组', isinstance(pets, list), type(pets).__name__)
check('pet/list 数量 2', len(pets) == 2, str(len(pets)))
by_name = {p['name']: p for p in pets}
check('豆豆 is_shared=0 且 OWNER',
      by_name.get('豆豆', {}).get('is_shared') == 0 and by_name.get('豆豆', {}).get('permission') == 'OWNER',
      str(by_name.get('豆豆')))
check('雪球 is_shared=1 且 EDITOR',
      by_name.get('雪球', {}).get('is_shared') == 1 and by_name.get('雪球', {}).get('permission') == 'EDITOR',
      str(by_name.get('雪球')))
check('latest_weight 取到 12.4', by_name.get('豆豆', {}).get('latest_weight') == 12.4,
      str(by_name.get('豆豆', {}).get('latest_weight')))
check('follow_time 有值', bool(by_name.get('豆豆', {}).get('follow_time')))

dou = by_name['豆豆']['id']

# 5. 宠物详情
status, body, _ = call('GET', '/pet/%d' % dou, token=token)
detail = body.get('data') or {}
check('pet 详情含 owner_name/remark',
      detail.get('owner_name') == '铲屎官' and detail.get('remark') is not None, str(detail))

# 6. 记录分页
status, body, _ = call('GET', '/records?pet_id=%d&page=1&pageSize=100' % dou, token=token)
page = body.get('data') or {}
check('records 返回分页对象', all(k in page for k in ('list', 'total', 'page', 'pageSize')), str(page.keys()))
check('records total=9', page.get('total') == 9, str(page.get('total')))
first = (page.get('list') or [{}])[0]
check('record 字段齐全',
      all(k in first for k in ('id', 'pet_id', 'type', 'value', 'content', 'record_time', 'icon')),
      str(first))
check('record_time 格式 YYYY-MM-DD HH:MM:SS',
      len(str(first.get('record_time'))) == 19 and 'T' not in str(first.get('record_time')),
      str(first.get('record_time')))

# 7. 记录按 type 过滤
status, body, _ = call('GET', '/records?pet_id=%d&type=WEIGHT&page=1&pageSize=100' % dou, token=token)
check('records type 过滤 total=5', (body.get('data') or {}).get('total') == 5,
      str((body.get('data') or {}).get('total')))

# 8. 新增记录
status, body, _ = call('POST', '/records',
                       {'pet_id': dou, 'type': 'WATER', 'value': '150', 'content': '饮水|测试'}, token=token)
new_record = body.get('data') or {}
check('新增记录 value 是数值', new_record.get('value') == 150, str(new_record))

# 9. 日程 month 过滤 + 分页
month = datetime.datetime.now().strftime('%Y-%m')
status, body, _ = call('GET', '/schedules?pet_id=%d&month=%s&pageSize=100' % (dou, month), token=token)
sched_page = body.get('data') or {}
check('schedules 分页对象', 'total' in sched_page and 'list' in sched_page, str(sched_page.keys()))
one = (sched_page.get('list') or [{}])[0]
check('schedule 三种时间字段都在',
      bool(one.get('schedule_time')) and bool(one.get('scheduled_time')) and bool(one.get('time')), str(one))

# 10. 待办统计（ProfilePage 用 total）
status, body, _ = call('GET', '/schedules?status=0&page=1&pageSize=1', token=token)
check('schedules total 可用于统计', (body.get('data') or {}).get('total', 0) >= 4,
      str((body.get('data') or {}).get('total')))

# 11. 新增 + 改状态 + 删除日程
schedule_time = (datetime.datetime.now() + datetime.timedelta(days=2)).strftime('%Y-%m-%d 09:00:00')
status, body, _ = call('POST', '/schedules',
                       {'pet_id': dou, 'type': 'FEED', 'icon': '/icons/feed.png',
                        'title': '冒烟测试日程', 'content': '自动化', 'schedule_time': schedule_time},
                       token=token)
sid = (body.get('data') or {}).get('id')
check('新增日程成功', body.get('code') == 200 and sid, str(body))
status, body, _ = call('PUT', '/schedules/status', {'id': sid, 'status': 1}, token=token)
check('改日程状态成功', (body.get('data') or {}).get('status') == 1, str(body))
status, body, _ = call('DELETE', '/schedules/%d' % sid, token=token)
check('删除日程成功', body.get('code') == 200 and body.get('data') is True, str(body))

# 12. 家庭成员
status, body, _ = call('GET', '/followers?pet_id=%d' % dou, token=token)
members = body.get('data') or []
check('followers 2 人', len(members) == 2, str(members))
check('followers 字段齐全',
      all(k in members[0] for k in ('id', 'pet_id', 'follower_user_id', 'nickname', 'phone',
                                    'avatar_url', 'permission', 'create_time')), str(members[0]))

roommate = next((m for m in members if m.get('phone') == '13700137000'), {})
status, body, _ = call('POST', '/follow', {'pet_id': dou, 'phone': '13700137000', 'permission': 'ADMIN'},
                       token=token)
check('POST /follow 更新已存在成员权限', (body.get('data') or {}).get('permission') == 'ADMIN', str(body))
status, body, _ = call('PUT', '/follow',
                       {'pet_id': dou, 'follower_user_id': roommate.get('follower_user_id'),
                        'permission': 'VIEWER'}, token=token)
check('PUT /follow 返回 permission', (body.get('data') or {}).get('permission') == 'VIEWER', str(body))

# 13. VIEWER 不能写 -> code 403（不能是 401）
status, body, _ = call('POST', '/users/login', {'phone': '13700137000', 'password': '123456'})
viewer_token = (body.get('data') or {}).get('token')
status, body, _ = call('POST', '/records',
                       {'pet_id': dou, 'type': 'FEED', 'value': '1', 'content': 'FEED|越权'},
                       token=viewer_token)
check('VIEWER 写记录被拒', body.get('code') == 403, str(body))

# 14. 上传 + 读取图片
png_1px = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='
status, body, _ = call('POST', '/upload', {'base64': png_1px, 'ext': 'png'}, token=token)
url = (body.get('data') or {}).get('url')
check('上传返回相对路径', isinstance(url, str) and url.startswith('/img/') and not url.startswith('http'), str(body))
status, data, ctype = call('GET', url, raw=True)
check('图片可匿名读取', status == 200 and ctype == 'image/png', '%s %s' % (status, ctype))

# 15. 新增/修改/删除宠物
status, body, _ = call('POST', '/pet',
                       {'name': '冒烟小狗', 'breed': '柴犬', 'gender': 1, 'birthday': '2024-01-01',
                        'remark': '测试', 'avatar_url': url}, token=token)
new_pet = body.get('data') or {}
pid = new_pet.get('id')
check('新增宠物成功', body.get('code') == 200 and pid, str(body))
status, body, _ = call('PUT', '/pet/%d' % pid, {'avatar_url': url}, token=token)
check('修改宠物成功', (body.get('data') or {}).get('avatar_url') == url, str(body))
status, body, _ = call('DELETE', '/pet/%d' % pid, token=token)
check('删除宠物成功', body.get('code') == 200 and body.get('data') is True, str(body))

# 16. 注册
phone = '135' + str(random.randint(10000000, 99999999))
status, body, _ = call('POST', '/users/register', {'phone': phone, 'password': '123456', 'nickname': '新用户'})
check('注册成功', body.get('code') == 200 and (body.get('data') or {}).get('phone') == phone, str(body))

# 17. 登出后 token 失效 -> 401
status, body, _ = call('POST', '/users/logout', {}, token=token)
check('登出成功', body.get('code') == 200, str(body))
status, body, _ = call('GET', '/pet/list', token=token)
check('登出后 token 失效 code=401', body.get('code') == 401, str(body))

# 18. 错误密码仍是 HTTP 200 的业务错误
status, body, _ = call('POST', '/users/login', {'phone': '13800138000', 'password': 'wrong'})
check('错误密码返回业务错误', body.get('code') == 400 and status == 200, '%s %s' % (status, body))

failed = [r for r in results if not r[1]]
print('\n总计 %d 项，通过 %d 项，失败 %d 项' % (len(results), len(results) - len(failed), len(failed)))
sys.exit(1 if failed else 0)
