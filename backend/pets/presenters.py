"""宠物输出结构：字段名同时满足 PetInfo / PetDetail / ManagePet 三个前端模型。"""
from core.permissions import OWNER
from core.utils import age_months, fmt_dt


def latest_weight(pet):
    """取最近一条 WEIGHT 记录；没有记录就退回建档时填的体重。"""
    record = (
        pet.records.filter(type='WEIGHT', value__isnull=False)
        .order_by('-record_time', '-id')
        .only('value')
        .first()
    )
    if record is not None and record.value is not None:
        return float(record.value)
    return float(pet.weight or 0)


def pet_payload(pet, permission, follow_time=None):
    weight = latest_weight(pet)
    return {
        'id': pet.id,
        'name': pet.name,
        'nickname': pet.name,
        'species': pet.species,
        'breed': pet.breed,
        'gender': pet.gender,
        'birthday': pet.birthday,
        'age': age_months(pet.birthday),
        'avatar': pet.avatar_url,
        'avatar_url': pet.avatar_url,
        'weight': weight,
        'latest_weight': weight,
        # 客户端用 `=== 1` 判断是否别人共享给我的，必须是 0/1 而不是布尔值
        'is_shared': 0 if permission == OWNER else 1,
        'permission': permission,
        'follow_time': follow_time,
        'owner_id': pet.owner_id,
        'owner_name': pet.owner.nickname,
        'remark': pet.remark,
        'create_time': fmt_dt(pet.create_time),
    }
