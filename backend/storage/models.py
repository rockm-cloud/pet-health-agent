from django.db import models


class StoredImage(models.Model):
    """图片二进制直接存 MySQL BLOB（用户选择 4B），通过 /img/<key>.<ext> 对外提供。"""

    key = models.CharField('文件名', max_length=32, unique=True)
    ext = models.CharField('扩展名', max_length=8)
    content_type = models.CharField('MIME', max_length=32)
    size = models.IntegerField('字节数', default=0)
    data = models.BinaryField('内容')
    create_time = models.DateTimeField('上传时间', auto_now_add=True)

    class Meta:
        db_table = 'stored_image'
        ordering = ['-id']
        verbose_name = '图片'

    def __str__(self):
        return '%s.%s' % (self.key, self.ext)

    @property
    def url(self):
        return '/img/%s.%s' % (self.key, self.ext)
