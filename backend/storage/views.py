"""图片上传与读取。

契约要点：
- POST /upload 收 {base64, ext}，返回 {"url": "/img/xxx.png"}（相对路径！前端会自己拼 baseUrl）
- GET /img/<key>.<ext> 必须免鉴权：ArkUI 的 Image 组件不会带 authorization 头
"""
import base64
import binascii
import logging
import uuid

from django.http import HttpResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated

from core.envelope import fail, ok
from storage.models import StoredImage

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 8 * 1024 * 1024
EXT_CONTENT_TYPES = {
    'png': 'image/png',
    'jpg': 'image/jpeg',
    'jpeg': 'image/jpeg',
    'webp': 'image/webp',
    'gif': 'image/gif',
}
# 1x1 透明 PNG，用于 /icons/* 兜底，避免旧数据引用图标路径时图片加载失败
TRANSPARENT_PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='
)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def upload(request):
    if request.method == 'GET':
        return fail('请使用 POST 上传图片')

    body = request.data or {}
    raw = str(body.get('base64') or '').strip()
    ext = str(body.get('ext') or 'jpg').strip().lower().lstrip('.')
    if ext == 'jpeg':
        ext = 'jpg'
    if not raw:
        return fail('缺少图片内容')
    if ext not in EXT_CONTENT_TYPES:
        return fail('不支持的图片格式：%s' % ext)

    # 兼容前端可能带上的 data:image/png;base64, 前缀
    if raw.startswith('data:'):
        raw = raw.split(',', 1)[-1]

    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        return fail('图片 base64 内容不合法')

    size = len(data)
    if size == 0:
        return fail('图片内容为空')
    if size > MAX_IMAGE_BYTES:
        return fail('图片不能超过 8MB')

    image = StoredImage.objects.create(
        key=uuid.uuid4().hex,
        ext=ext,
        content_type=EXT_CONTENT_TYPES[ext],
        size=size,
        data=data,
    )
    logger.info('图片上传成功 %s (%d bytes)', image.url, size)
    return ok({'url': image.url, 'size': size}, '上传成功')


@api_view(['GET'])
@permission_classes([AllowAny])
def image_by_name(request, filename):
    name = filename.rsplit('.', 1)
    if len(name) != 2:
        return HttpResponse(status=404)
    key, ext = name
    image = StoredImage.objects.filter(key=key, ext=ext.lower()).only('data', 'content_type').first()
    if image is None:
        return HttpResponse(status=404)
    response = HttpResponse(bytes(image.data), content_type=image.content_type)
    # 图片内容不会变，让客户端缓存一天
    response['Cache-Control'] = 'public, max-age=86400'
    return response


@api_view(['GET'])
@permission_classes([AllowAny])
def icon_by_name(request, filename):
    return HttpResponse(TRANSPARENT_PNG, content_type='image/png')
