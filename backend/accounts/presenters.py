"""用户对象的输出结构。

注意：客户端同时读 avatar 和 avatar_url（home 用 avatar_url、ProfilePage 用 avatar_url），
所以两个字段都要给，值相同。
"""
from core.utils import fmt_dt


def user_brief(user):
    return {
        'id': user.id,
        'phone': user.phone,
        'nickname': user.nickname,
        'avatar': user.avatar_url,
        'avatar_url': user.avatar_url,
        'username': user.nickname,
    }


def user_full(user):
    data = user_brief(user)
    data['create_time'] = fmt_dt(user.create_time)
    return data
