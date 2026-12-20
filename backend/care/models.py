from django.db import models

from pets.models import Pet


class HealthRecord(models.Model):
    """健康记录。value 存数值，content 里同时保存「中文分类|备注」以兼容前端筛选。"""

    TYPE_FEED = 'FEED'
    TYPE_WATER = 'WATER'
    TYPE_WALK = 'WALK'
    TYPE_WEIGHT = 'WEIGHT'
    TYPE_VACCINE = 'VACCINE'
    TYPE_MEDICINE = 'MEDICINE'
    TYPE_CARE = 'CARE'
    TYPE_REVISIT = 'REVISIT'
    TYPE_CHOICES = [
        (TYPE_FEED, '喂食'),
        (TYPE_WATER, '饮水'),
        (TYPE_WALK, '遛弯'),
        (TYPE_WEIGHT, '称重'),
        (TYPE_VACCINE, '疫苗'),
        (TYPE_MEDICINE, '用药'),
        (TYPE_CARE, '护理'),
        (TYPE_REVISIT, '复诊'),
    ]

    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name='records')
    type = models.CharField('类型', max_length=16, choices=TYPE_CHOICES)
    value = models.FloatField('数值', null=True, blank=True)
    content = models.TextField('内容', null=True, blank=True)
    icon = models.CharField('图标', max_length=64, null=True, blank=True)
    record_time = models.DateTimeField('记录时间')
    create_time = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'health_record'
        ordering = ['-record_time', '-id']
        verbose_name = '健康记录'

    def __str__(self):
        return '%s-%s' % (self.pet_id, self.type)


class Schedule(models.Model):
    """提醒日程。status: 0 待完成 / 1 已完成 / 2 已取消。"""

    STATUS_PENDING = 0
    STATUS_DONE = 1
    STATUS_CANCELED = 2

    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name='schedules')
    type = models.CharField('类型', max_length=16, default=HealthRecord.TYPE_CARE)
    icon = models.CharField('图标', max_length=64, null=True, blank=True)
    title = models.CharField('标题', max_length=64)
    content = models.TextField('详细描述', null=True, blank=True)
    schedule_time = models.DateTimeField('提醒时间')
    status = models.SmallIntegerField('状态', default=STATUS_PENDING)
    create_time = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'pet_schedule'
        ordering = ['schedule_time', 'id']
        verbose_name = '提醒日程'

    def __str__(self):
        return '%s-%s' % (self.pet_id, self.title)
