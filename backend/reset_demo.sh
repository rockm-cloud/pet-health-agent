#!/bin/sh
# 重置演示数据：清空演示账号名下的宠物并重新导入（含布丁），评测前使用
set -e
python manage.py seed_demo --force
python manage.py shell -c "from django.contrib.auth import get_user_model; from pets.models import Pet; U=get_user_model(); b=U.objects.get(phone='13800138000'); Pet.objects.get_or_create(owner=b, name='\u5e03\u4e01', defaults=dict(species='dog', breed='\u4e2d\u534e\u7530\u56ed\u72ac', gender=0, birthday='2020-06-01', weight=0)); print('pets:', list(Pet.objects.values_list('id','name')))"
echo "[backend] demo data reset."
