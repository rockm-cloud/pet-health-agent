"""把 DRF/Django 的异常统一翻译成客户端认识的 {code,msg,data}。

关键约定（由 AxiosInterceptor 决定）：
- 认证失败必须是 HTTP 200 + code=401，前端才会清 token 并跳登录页；
- 权限不足只能是 code=403（若返回 401 会把用户踢下线）。
"""
import logging

from django.core.exceptions import ObjectDoesNotExist
from django.http import Http404
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
    ValidationError,
)
from rest_framework.response import Response

logger = logging.getLogger(__name__)


def envelope_exception_handler(exc, context):
    if isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
        detail = getattr(exc, 'detail', None)
        msg = str(detail) if detail else '登录已过期，请重新登录'
        return Response({'code': 401, 'msg': msg, 'data': None}, status=200)

    if isinstance(exc, PermissionDenied):
        detail = getattr(exc, 'detail', None)
        msg = str(detail) if detail else '没有操作权限'
        return Response({'code': 403, 'msg': msg, 'data': None}, status=200)

    if isinstance(exc, (Http404, ObjectDoesNotExist)):
        return Response({'code': 404, 'msg': '数据不存在', 'data': None}, status=200)

    if isinstance(exc, ValidationError):
        detail = exc.detail
        if isinstance(detail, dict):
            msg = '；'.join('%s: %s' % (k, v) for k, v in detail.items())
        else:
            msg = str(detail)
        return Response({'code': 400, 'msg': msg, 'data': None}, status=200)

    # 未预期的异常：打日志并返回 500，前端会提示「服务器错误：500」
    logger.exception('接口处理异常: %s', exc)
    return Response(
        {'code': 500, 'msg': '服务器内部错误：%s' % exc, 'data': None},
        status=500,
    )
