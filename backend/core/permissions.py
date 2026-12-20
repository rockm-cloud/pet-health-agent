"""宠物权限判定：OWNER > ADMIN > EDITOR > VIEWER。"""
from rest_framework.exceptions import PermissionDenied

OWNER = 'OWNER'
ADMIN = 'ADMIN'
EDITOR = 'EDITOR'
VIEWER = 'VIEWER'

# 能新增/修改健康记录、日程、宠物基本资料
WRITE_ROLES = {OWNER, ADMIN, EDITOR}
# 能管理家庭成员（增删改权限）
MANAGE_ROLES = {OWNER, ADMIN}


def permission_of(pet, user):
    """返回当前用户对这只宠物的权限，无权限返回 None。"""
    if pet.owner_id == user.id:
        return OWNER
    from pets.models import PetMember

    member = PetMember.objects.filter(pet_id=pet.id, user_id=user.id).only('permission').first()
    return member.permission if member else None


def can_write(permission):
    return permission in WRITE_ROLES


def can_manage(permission):
    return permission in MANAGE_ROLES


def ensure_member(pet, user):
    permission = permission_of(pet, user)
    if permission is None:
        raise PermissionDenied('无权访问该宠物的数据')
    return permission


def ensure_write(pet, user):
    permission = ensure_member(pet, user)
    if not can_write(permission):
        # 注意返回 403 而不是 401，避免前端误判为登录失效
        raise PermissionDenied('当前权限为仅查看，不能修改数据')
    return permission


def ensure_manage(pet, user):
    permission = ensure_member(pet, user)
    if not can_manage(permission):
        raise PermissionDenied('只有宠物主人或管理员可以管理家庭成员')
    return permission
