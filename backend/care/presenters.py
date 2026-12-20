"""记录与日程的输出结构。

日程的三种时间字段名（schedule_time / scheduled_time / time）客户端都会读，
这里全部输出，避免各页面的兼容分支漏掉某一种。
"""
from core.utils import fmt_dt


def record_payload(record):
    return {
        'id': record.id,
        'pet_id': record.pet_id,
        'type': record.type,
        'value': record.value,
        'content': record.content,
        'note': record.content,
        'record_time': fmt_dt(record.record_time),
        'created_at': fmt_dt(record.create_time),
        'icon': record.icon,
    }


def schedule_payload(schedule):
    time_text = fmt_dt(schedule.schedule_time)
    return {
        'id': schedule.id,
        'pet_id': schedule.pet_id,
        'type': schedule.type,
        'icon': schedule.icon,
        'title': schedule.title,
        'content': schedule.content,
        'remark': schedule.content,
        'schedule_time': time_text,
        'scheduled_time': time_text,
        'time': time_text,
        'status': schedule.status,
        'date': time_text[:10] if time_text else None,
        'created_at': fmt_dt(schedule.create_time),
    }
