from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models


class UserManager(DjangoUserManager):
    """用手机号作为登录名，password 统一走 set_password（bcrypt 哈希）。"""

    def create_user(self, phone, password=None, **extra_fields):
        if not phone:
            raise ValueError('手机号不能为空')
        extra_fields.setdefault('nickname', '铲屎官')
        user = self.model(phone=phone, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(phone, password, **extra_fields)


class User(AbstractUser):
    username = None
    phone = models.CharField('手机号', max_length=11, unique=True)
    nickname = models.CharField('昵称', max_length=32, default='铲屎官')
    # 存相对路径 /img/xxx.png，客户端会自己拼 baseUrl
    avatar_url = models.CharField('头像', max_length=255, blank=True, null=True)
    create_time = models.DateTimeField('注册时间', auto_now_add=True)

    USERNAME_FIELD = 'phone'
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        db_table = 'app_user'
        verbose_name = '用户'

    def __str__(self):
        return '%s(%s)' % (self.nickname, self.phone)
