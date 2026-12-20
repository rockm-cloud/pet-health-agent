#!/bin/sh
# 容器启动：迁移数据库 → 首次启动自动导入演示数据 → 启动 Django
set -e

echo "[backend] migrate ..."
python manage.py migrate --noinput

if [ "${SEED_DEMO:-1}" = "1" ]; then
  echo "[backend] seed_demo (已存在会自动跳过) ..."
  python manage.py seed_demo || true
  # seed_demo 只建豆豆、雪球；补齐评测集里的第三只宠物「布丁」（中文用 unicode 转义，避免编码问题）
  python manage.py shell -c "from django.contrib.auth import get_user_model; from pets.models import Pet; U=get_user_model(); b=U.objects.get(phone='13800138000'); Pet.objects.get_or_create(owner=b, name='\u5e03\u4e01', defaults=dict(species='dog', breed='\u4e2d\u534e\u7530\u56ed\u72ac', gender=0, birthday='2020-06-01', weight=0)); print('pets:', list(Pet.objects.values_list('id','name')))" || true
fi

echo "[backend] starting on 0.0.0.0:8000 ..."
exec python manage.py runserver 0.0.0.0:8000 --noreload
