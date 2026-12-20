"""时间、分页等通用工具。

客户端只认 "YYYY-MM-DD HH:MM:SS" 字符串（record.ets 用 substring(5,16) 截取展示），
所以统一在这里格式化，避免 ISO 带 T 的格式漏到接口里。
"""
from datetime import datetime

DT_FORMAT = '%Y-%m-%d %H:%M:%S'


def fmt_dt(value):
    if not value:
        return None
    return value.strftime(DT_FORMAT)


def parse_dt(text, default=None):
    """兼容 'YYYY-MM-DD HH:MM:SS' / ISO 带 T / 只有日期 三种写法。"""
    if not text:
        return default
    raw = str(text).strip().replace('T', ' ')
    for pattern in (DT_FORMAT, '%Y-%m-%d %H:%M', '%Y-%m-%d'):
        try:
            return datetime.strptime(raw, pattern)
        except ValueError:
            continue
    return default


def parse_date(text):
    """返回 'YYYY-MM-DD'，非法值返回 None。"""
    if not text:
        return None
    raw = str(text).strip().replace('/', '-')
    try:
        return datetime.strptime(raw[:10], '%Y-%m-%d').strftime('%Y-%m-%d')
    except ValueError:
        return None


def age_months(birthday):
    """按生日算月龄，客户端 PetManagePage 里自己会转成「x 岁 y 个月」。"""
    birth = parse_dt(birthday)
    if not birth:
        return 0
    today = datetime.now()
    months = (today.year - birth.year) * 12 + (today.month - birth.month)
    if today.day < birth.day:
        months -= 1
    return max(months, 0)


def as_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def as_float(value, default=None):
    if value is None or value == '':
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def paginate(queryset, request, presenter, default_size=20, max_size=500):
    page = max(as_int(request.query_params.get('page'), 1), 1)
    size = as_int(request.query_params.get('pageSize'), default_size)
    size = min(max(size, 1), max_size)
    total = queryset.count()
    rows = list(queryset[(page - 1) * size: page * size])
    return {
        'list': [presenter(row) for row in rows],
        'total': total,
        'page': page,
        'pageSize': size,
    }
