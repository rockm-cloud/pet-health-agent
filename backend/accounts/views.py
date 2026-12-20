"""账号相关接口：/users/register、/users/login、/users/logout、/users/user-info"""
import logging
import re
from datetime import datetime

from django.contrib.auth import get_user_model
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from accounts.presenters import user_brief, user_full
from core.auth import decode_token, issue_token
from core.envelope import fail, ok
from core.models import RevokedToken

logger = logging.getLogger(__name__)

PHONE_RE = re.compile(r'^1\d{10}$')
MIN_PASSWORD_LEN = 6

User = get_user_model()


@api_view(['POST'])
def register(request):
    body = request.data or {}
    phone = str(body.get('phone') or '').strip()
    password = str(body.get('password') or '')
    nickname = str(body.get('nickname') or '').strip() or '铲屎官'

    if not PHONE_RE.match(phone):
        return fail('请输入正确的 11 位手机号')
    if len(password) < MIN_PASSWORD_LEN:
        return fail('密码至少 %d 位' % MIN_PASSWORD_LEN)
    if User.objects.filter(phone=phone).exists():
        return fail('该手机号已注册，请直接登录')

    user = User.objects.create_user(phone=phone, password=password, nickname=nickname)
    logger.info('新用户注册: %s', phone)
    return ok(user_brief(user), '注册成功')


@api_view(['POST'])
def login(request):
    body = request.data or {}
    phone = str(body.get('phone') or '').strip()
    password = str(body.get('password') or '')

    if not phone or not password:
        return fail('手机号和密码不能为空')

    user = User.objects.filter(phone=phone).first()
    if user is None or not user.check_password(password):
        # 不区分「账号不存在」和「密码错误」，避免撞库
        return fail('手机号或密码错误')
    if not user.is_active:
        return fail('账号已被禁用')

    return ok({'token': issue_token(user), 'user': user_full(user)}, '登录成功')


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    """把当前 token 的 jti 写入黑名单；其余设备上的 token 不受影响。"""
    try:
        payload = decode_token(request.auth)
    except Exception:
        return ok(True, '已退出登录')

    jti = payload.get('jti')
    if jti:
        RevokedToken.objects.get_or_create(
            jti=jti,
            defaults={'expires_at': datetime.fromtimestamp(payload.get('exp', 0))},
        )
        # 顺手清理已过期的黑名单记录
        RevokedToken.objects.filter(expires_at__lt=datetime.now()).delete()
    return ok(True, '已退出登录')


@api_view(['GET', 'PUT'])
@permission_classes([IsAuthenticated])
def user_info(request):
    user = request.user

    if request.method == 'GET':
        return ok(user_full(user))

    body = request.data or {}
    changed = False
    if 'nickname' in body:
        nickname = str(body.get('nickname') or '').strip()
        if not nickname:
            return fail('昵称不能为空')
        user.nickname = nickname
        changed = True
    # 客户端两个字段名都可能出现，取第一个存在的
    if 'avatar_url' in body or 'avatar' in body:
        avatar = body.get('avatar_url')
        if avatar is None:
            avatar = body.get('avatar')
        user.avatar_url = str(avatar).strip() if avatar else None
        changed = True
    if changed:
        user.save(update_fields=['nickname', 'avatar_url'])
    return ok(user_full(user), '保存成功')
