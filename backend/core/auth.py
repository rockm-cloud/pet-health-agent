"""JWT 认证：客户端把 token 原样放在 authorization 头里（没有 Bearer 前缀）。"""
import uuid
from datetime import datetime, timedelta

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from core.models import RevokedToken

ALGORITHM = 'HS256'


def issue_token(user):
    expire_at = datetime.now() + timedelta(days=settings.JWT_EXPIRE_DAYS)
    payload = {
        'uid': user.id,
        'jti': uuid.uuid4().hex,
        'exp': expire_at,
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)
    # PyJWT 2.x 返回 str，1.x 返回 bytes，统一成 str
    return token if isinstance(token, str) else token.decode('utf-8')


def decode_token(raw_token):
    return jwt.decode(raw_token, settings.SECRET_KEY, algorithms=[ALGORITHM])


class RawTokenAuthentication(BaseAuthentication):
    """解析 authorization 头，兼容带/不带 Bearer 前缀两种写法。"""

    def authenticate(self, request):
        raw = request.META.get('HTTP_AUTHORIZATION') or ''
        token = raw.strip()
        if not token:
            return None
        if token.lower().startswith('bearer '):
            token = token[7:].strip()

        try:
            payload = decode_token(token)
        except jwt.ExpiredSignatureError:
            raise AuthenticationFailed('登录已过期，请重新登录')
        except jwt.InvalidTokenError:
            raise AuthenticationFailed('登录凭证无效，请重新登录')

        jti = payload.get('jti')
        if jti and RevokedToken.objects.filter(jti=jti).exists():
            raise AuthenticationFailed('登录状态已失效，请重新登录')

        user_id = payload.get('uid')
        user = get_user_model().objects.filter(pk=user_id, is_active=True).first()
        if user is None:
            raise AuthenticationFailed('账号不存在或已被禁用')
        return (user, token)
