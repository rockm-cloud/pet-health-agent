from django.conf import settings
from django.db import models


class Pet(models.Model):
    GENDER_UNKNOWN = 0
    GENDER_MALE = 1
    GENDER_FEMALE = 2

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='owned_pets', verbose_name='主人'
    )
    name = models.CharField('名字', max_length=32)
    species = models.CharField('物种', max_length=16, default='dog')
    breed = models.CharField('品种', max_length=32, blank=True, null=True)
    gender = models.SmallIntegerField('性别', default=GENDER_UNKNOWN)
    # 直接存 'YYYY-MM-DD'，与客户端校验的正则和展示逻辑一致，避免时区转换
    birthday = models.CharField('生日', max_length=10, blank=True, null=True)
    weight = models.FloatField('基础体重', default=0)
    remark = models.TextField('备注', blank=True, null=True)
    avatar_url = models.CharField('头像', max_length=255, blank=True, null=True)
    create_time = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'pet'
        ordering = ['id']
        verbose_name = '宠物'

    def __str__(self):
        return self.name


class PetMember(models.Model):
    """宠物共享成员。主人不写在这张表里，权限由 owner 字段隐含。"""

    ROLE_ADMIN = 'ADMIN'
    ROLE_EDITOR = 'EDITOR'
    ROLE_VIEWER = 'VIEWER'
    ROLE_CHOICES = [
        (ROLE_ADMIN, '管理员'),
        (ROLE_EDITOR, '编辑者'),
        (ROLE_VIEWER, '仅查看'),
    ]

    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='pet_memberships'
    )
    permission = models.CharField('权限', max_length=8, choices=ROLE_CHOICES, default=ROLE_VIEWER)
    create_time = models.DateTimeField('加入时间', auto_now_add=True)

    class Meta:
        db_table = 'pet_member'
        unique_together = ('pet', 'user')
        ordering = ['id']
        verbose_name = '家庭成员'

    def __str__(self):
        return '%s -> %s' % (self.user_id, self.permission)
