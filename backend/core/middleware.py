"""接口签名用的 CORS 中间件。

鸿蒙客户端本身不受同源策略限制，但用浏览器 / Apifox 联调时需要跨域头；
顺带把 OPTIONS 预检直接短路掉，避免被认证拦截。
"""
from django.http import HttpResponse


class CorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == 'OPTIONS':
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        response['Access-Control-Allow-Origin'] = '*'
        response['Access-Control-Allow-Headers'] = '*'
        response['Access-Control-Allow-Methods'] = 'GET,POST,PUT,DELETE,OPTIONS'
        return response
