"""统一响应体：{code, msg, data}。业务错误一律 HTTP 200，靠 code 区分。"""
from rest_framework.response import Response

CODE_OK = 200
CODE_BAD_REQUEST = 400
CODE_UNAUTHORIZED = 401
CODE_FORBIDDEN = 403
CODE_NOT_FOUND = 404
CODE_SERVER_ERROR = 500


def ok(data=None, msg='success'):
    return Response({'code': CODE_OK, 'msg': msg, 'data': data})


def fail(msg, code=CODE_BAD_REQUEST, data=None):
    return Response({'code': code, 'msg': msg, 'data': data})
