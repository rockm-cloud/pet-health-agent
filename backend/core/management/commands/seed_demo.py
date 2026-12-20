"""把 mock_server.py 里的演示数据原样导入 MySQL。

- 3 个账号（密码都是 123456）：13800138000 铲屎官 / 13900139000 妈妈 / 13700137000 室友
- 豆豆（柯基）归铲屎官，妈妈是 EDITOR、室友是 VIEWER
- 雪球（英短）归妈妈，共享给铲屎官（EDITOR）→ /pet/list 里 is_shared=1
- 图片用同一张 64x64 橙色 PNG，存进 BLOB 表，头像统一引用 /img/seeddemo.png
"""
import base64
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from care.models import HealthRecord, Schedule
from pets.models import Pet, PetMember
from storage.models import StoredImage

DEMO_PASSWORD = '123456'
DEMO_PHONES = ['13800138000', '13900139000', '13700137000']
SEED_IMAGE_KEY = 'seeddemo'

MOCK_PNG_BASE64 = (
    'iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAAAABPSURBVHja7c9BCQAACASw62syC/o2gm9hsALLdL0W'
    'AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAYHLAgGloeEAAAAASUVO'
    'RA=='
)


class Command(BaseCommand):
    help = '导入 mock_server.py 的演示数据（宠物/记录/日程/家庭成员/图片）'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='删除旧演示数据后重新导入')

    def handle(self, *args, **options):
        user_model = get_user_model()
        force = options['force']

        if user_model.objects.filter(phone=DEMO_PHONES[0]).exists():
            if not force:
                self.stdout.write(self.style.WARNING(
                    '演示数据已存在；如需重新导入请追加 --force'
                ))
                return
            Pet.objects.filter(owner__phone__in=DEMO_PHONES).delete()
            user_model.objects.filter(phone__in=DEMO_PHONES).delete()
            StoredImage.objects.filter(key=SEED_IMAGE_KEY).delete()
            self.stdout.write('已清理旧演示数据')

        now = datetime.now()

        def ts(days=0, hours=0):
            return now + timedelta(days=days, hours=hours)

        # ---------- 图片（BLOB）----------
        png = base64.b64decode(MOCK_PNG_BASE64)
        image = StoredImage.objects.create(
            key=SEED_IMAGE_KEY,
            ext='png',
            content_type='image/png',
            size=len(png),
            data=png,
        )
        avatar = image.url  # /img/seeddemo.png

        # ---------- 用户 ----------
        boss = user_model.objects.create_user(
            phone='13800138000', password=DEMO_PASSWORD, nickname='铲屎官', avatar_url=avatar
        )
        mother = user_model.objects.create_user(
            phone='13900139000', password=DEMO_PASSWORD, nickname='妈妈', avatar_url=avatar
        )
        roommate = user_model.objects.create_user(
            phone='13700137000', password=DEMO_PASSWORD, nickname='室友', avatar_url=avatar
        )
        # 让「相伴 x 天」有内容可显示
        user_model.objects.filter(pk=boss.pk).update(create_time=now - timedelta(days=200))

        # ---------- 宠物 ----------
        doudou = Pet.objects.create(
            owner=boss, name='豆豆', species='dog', breed='柯基', gender=1,
            birthday='2023-05-01', weight=12.5, remark='活泼好动、怕打雷', avatar_url=avatar,
        )
        xueqiu = Pet.objects.create(
            owner=mother, name='雪球', species='cat', breed='英短', gender=0,
            birthday='2022-09-10', weight=4.2, avatar_url=avatar,
        )
        Pet.objects.filter(pk=doudou.pk).update(create_time=now - timedelta(days=180))
        Pet.objects.filter(pk=xueqiu.pk).update(create_time=now - timedelta(days=150))

        m1 = PetMember.objects.create(pet=doudou, user=mother, permission=PetMember.ROLE_EDITOR)
        m2 = PetMember.objects.create(pet=doudou, user=roommate, permission=PetMember.ROLE_VIEWER)
        m3 = PetMember.objects.create(pet=xueqiu, user=boss, permission=PetMember.ROLE_EDITOR)
        PetMember.objects.filter(pk=m1.pk).update(create_time=now - timedelta(days=120))
        PetMember.objects.filter(pk=m2.pk).update(create_time=now - timedelta(days=90))
        PetMember.objects.filter(pk=m3.pk).update(create_time=now - timedelta(days=60))

        # ---------- 健康记录（与 mock 完全一致）----------
        records = [
            ('WEIGHT', 12.5, 'WEIGHT|本周称重', ts(-6)),
            ('WEIGHT', 12.2, 'WEIGHT|', ts(-5)),
            ('WEIGHT', 12.3, 'WEIGHT|', ts(-4)),
            ('WEIGHT', 12.6, 'WEIGHT|', ts(-3)),
            ('WEIGHT', 12.4, 'WEIGHT|', ts(-2)),
            ('FEED', 80, 'FEED|吃得很香', ts(-1)),
            ('WATER', 200, 'WATER|', ts(-1)),
            ('WALK', 30, 'WALK|小区遛了一圈', ts(0)),
            ('VACCINE', 0, 'VACCINE|狂犬疫苗', ts(-10)),
        ]
        for record_type, value, content, record_time in records:
            HealthRecord.objects.create(
                pet=doudou, type=record_type, value=value, content=content, record_time=record_time
            )

        # ---------- 提醒日程 ----------
        schedules = [
            ('FEED', '/icons/feed.png', '喂食', '狗粮 80g', ts(0, 1)),
            ('WALK', '/icons/walk.png', '遛弯', '半小时', ts(0, 3)),
            ('MEDICINE', '/icons/deworm.png', '驱虫药', '', ts(1, 2)),
            ('REVISIT', '/icons/revisit.png', '复查', '牙齿', ts(3, 4)),
        ]
        for schedule_type, icon, title, content, schedule_time in schedules:
            Schedule.objects.create(
                pet=doudou, type=schedule_type, icon=icon, title=title,
                content=content or None, schedule_time=schedule_time, status=Schedule.STATUS_PENDING,
            )

        self.stdout.write(self.style.SUCCESS('演示数据导入完成'))
        self.stdout.write('  演示账号：13800138000 / %s' % DEMO_PASSWORD)
        self.stdout.write('  共享成员：13900139000（妈妈，编辑者）、13700137000（室友，仅查看）')
        self.stdout.write('  宠物：豆豆（我的，9 条记录 / 4 个日程）、雪球（妈妈共享给我）')
        self.stdout.write('  头像地址：%s' % avatar)
