from django.db import models


class RevokedToken(models.Model):
    """已登出的 token 黑名单（按 jti 记录），用于 /users/logout。"""

    jti = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    create_time = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'auth_revoked_token'
        verbose_name = '失效凭证'

    def __str__(self):
        return self.jti
