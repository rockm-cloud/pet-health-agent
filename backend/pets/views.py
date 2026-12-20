"""宠物档案与家庭成员接口。"""
import logging

from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from core.envelope import fail, ok
from core.permissions import OWNER, ensure_manage, ensure_member, ensure_write
from core.utils import as_float, as_int, fmt_dt, parse_date
from pets.models import Pet, PetMember
from pets.presenters import pet_payload

logger = logging.getLogger(__name__)
User = get_user_model()

ALLOWED_MEMBER_ROLES = {PetMember.ROLE_ADMIN, PetMember.ROLE_EDITOR, PetMember.ROLE_VIEWER}


def _visible_pets(user):
    """自己拥有的 + 别人共享给我的。"""
    return (
        Pet.objects.filter(Q(owner=user) | Q(members__user=user))
        .select_related('owner')
        .prefetch_related('members')
        .distinct()
        .order_by('id')
    )


def _role_and_follow_time(pet, user):
    if pet.owner_id == user.id:
        return OWNER, fmt_dt(pet.create_time)
    for member in pet.members.all():
        if member.user_id == user.id:
            return member.permission, fmt_dt(member.create_time)
    return None, None


def _get_pet(pet_id):
    return Pet.objects.select_related('owner').filter(pk=pet_id).first()


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def pet_list(request):
    """返回纯数组（record.ets / FamilyMembersPage 直接当数组用）。"""
    pets = _visible_pets(request.user)
    data = []
    for pet in pets:
        permission, follow_time = _role_and_follow_time(pet, request.user)
        if permission is None:
            continue
        data.append(pet_payload(pet, permission, follow_time))
    return ok(data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def pet_create(request):
    body = request.data or {}
    name = str(body.get('name') or '').strip()
    if not name:
        return fail('请填写宠物名字')

    pet = Pet.objects.create(
        owner=request.user,
        name=name,
        species=str(body.get('species') or 'dog').strip() or 'dog',
        breed=str(body.get('breed') or '').strip() or None,
        gender=as_int(body.get('gender'), 0),
        birthday=parse_date(body.get('birthday')),
        weight=as_float(body.get('weight'), 0) or 0,
        remark=str(body.get('remark') or '').strip() or None,
        avatar_url=str(body.get('avatar_url') or body.get('avatar') or '').strip() or None,
    )
    logger.info('用户 %s 新增宠物 %s', request.user.phone, pet.id)
    return ok(pet_payload(pet, OWNER, fmt_dt(pet.create_time)), '添加成功')


@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def pet_detail(request, pet_id):
    pet = _get_pet(pet_id)
    if pet is None:
        return fail('宠物不存在', 404)

    if request.method == 'GET':
        permission = ensure_member(pet, request.user)
        follow_time = fmt_dt(pet.create_time) if permission == OWNER else None
        if permission != OWNER:
            member = PetMember.objects.filter(pet=pet, user=request.user).first()
            follow_time = fmt_dt(member.create_time) if member else None
        return ok(pet_payload(pet, permission, follow_time))

    if request.method == 'DELETE':
        # 只有主人能删除整份档案
        if pet.owner_id != request.user.id:
            return fail('只有宠物主人可以删除档案', 403)
        pet.delete()
        return ok(True, '已删除')

    permission = ensure_write(pet, request.user)
    body = request.data or {}

    if 'name' in body:
        name = str(body.get('name') or '').strip()
        if not name:
            return fail('宠物名字不能为空')
        pet.name = name
    if 'breed' in body:
        pet.breed = str(body.get('breed') or '').strip() or None
    if 'gender' in body:
        pet.gender = as_int(body.get('gender'), pet.gender)
    if 'birthday' in body:
        pet.birthday = parse_date(body.get('birthday'))
    if 'remark' in body:
        pet.remark = str(body.get('remark') or '').strip() or None
    if 'species' in body:
        pet.species = str(body.get('species') or pet.species).strip() or pet.species
    if 'weight' in body:
        pet.weight = as_float(body.get('weight'), pet.weight) or 0
    if 'avatar_url' in body or 'avatar' in body:
        avatar = body.get('avatar_url')
        if avatar is None:
            avatar = body.get('avatar')
        pet.avatar_url = str(avatar).strip() if avatar else None
    pet.save()

    member = PetMember.objects.filter(pet=pet, user=request.user).first()
    follow_time = fmt_dt(pet.create_time) if permission == OWNER else fmt_dt(member.create_time)
    return ok(pet_payload(pet, permission, follow_time), '保存成功')


@api_view(['GET'])  # 指定该视图只处理GET请求
@permission_classes([IsAuthenticated])  # 设置权限类，要求用户必须认证登录
def followers(request):
    # 从请求查询参数中获取pet_id，并转换为整数，默认值为0
    pet_id = as_int(request.query_params.get('pet_id'), 0)
    # 根据pet_id获取宠物对象
    pet = _get_pet(pet_id)
    # 如果宠物不存在，返回错误信息，状态码为404
    if pet is None:
        return fail('宠物不存在', 404)
    # 确保当前用户是宠物成员
    ensure_member(pet, request.user)

    # 获取所有宠物成员，并关联用户信息，按id排序
    members = PetMember.objects.filter(pet=pet).select_related('user').order_by('id')
    data = []  # 初始化空列表用于存储成员数据
    # 遍历成员列表，构建返回数据
    for member in members:
        data.append({
            'id': member.id,  # 成员ID
            'pet_id': member.pet_id,  # 宠物ID
            # 客户端两个字段名都在用：MemberItem 读 follower_user_id，mock 里叫 user_id
            'user_id': member.user_id,  # 用户ID
            'follower_user_id': member.user_id,  # 关注者用户ID（与user_id相同）
            'nickname': member.user.nickname,  # 用户昵称
            'phone': member.user.phone,  # 用户手机号
            'avatar_url': member.user.avatar_url,  # 用户头像URL
            'permission': member.permission,  # 成员权限
            'create_time': fmt_dt(member.create_time),  # 格式化创建时间
        })
    return ok(data)  # 返回成功响应，包含成员数据列表


# 导入Django REST framework的装饰器和类
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

# 关注/取消关注宠物成员的视图函数
@api_view(['POST', 'PUT', 'DELETE'])  # 允许的HTTP方法：POST、PUT、DELETE
@permission_classes([IsAuthenticated])  # 要求用户已认证
def follow(request):
    # POST方法：添加宠物成员
    if request.method == 'POST':
        # 获取请求体数据
        body = request.data or {}
        # 根据ID获取宠物对象
        pet = _get_pet(as_int(body.get('pet_id'), 0))
        if pet is None:
            return fail('宠物不存在', 404)
        # 确保用户有管理权限
        ensure_manage(pet, request.user)

        # 获取并清理手机号
        phone = str(body.get('phone') or '').strip()
        if not phone:
            return fail('请输入对方的手机号')
        # 根据手机号查找目标用户
        target = User.objects.filter(phone=phone).first()
        if target is None:
            return fail('该手机号还没有注册账号')
        if target.id == pet.owner_id:
            return fail('对方已经是宠物主人')

        # 获取并验证权限参数
        permission = str(body.get('permission') or PetMember.ROLE_VIEWER).strip().upper()
        if permission not in ALLOWED_MEMBER_ROLES:
            return fail('权限参数不合法')

        # 创建或更新宠物成员记录
        member, created = PetMember.objects.get_or_create(
            pet=pet, user=target, defaults={'permission': permission}
        )
        if not created:
            member.permission = permission
            member.save(update_fields=['permission'])
        # 返回成功响应
        return ok({
            'id': member.id,
            'pet_id': pet.id,
            'follower_user_id': target.id,
            'permission': member.permission,
        }, '添加成功')

    # PUT方法：更新宠物成员权限
    if request.method == 'PUT':
        # 获取请求体数据
        body = request.data or {}
        # 根据ID获取宠物对象
        pet = _get_pet(as_int(body.get('pet_id'), 0))
        if pet is None:
            return fail('宠物不存在', 404)
        # 确保用户有管理权限
        ensure_manage(pet, request.user)

        # 获取目标用户ID和权限
        target_id = as_int(body.get('follower_user_id'), as_int(body.get('user_id'), 0))
        permission = str(body.get('permission') or '').strip().upper()
        if permission not in ALLOWED_MEMBER_ROLES:
            return fail('权限参数不合法')

        # 查找并更新宠物成员权限
        member = PetMember.objects.filter(pet=pet, user_id=target_id).first()
        if member is None:
            return fail('成员不存在', 404)
        member.permission = permission
        member.save(update_fields=['permission'])
        # 返回成功响应
        return ok({'permission': member.permission}, '权限已更新')

    # DELETE /follow?pet_id=1&follower_user_id=2
    pet_id = as_int(request.query_params.get('pet_id'), 0)
    pet = _get_pet(pet_id)
    if pet is None:
        return fail('宠物不存在', 404)
    ensure_manage(pet, request.user)

    target_id = as_int(request.query_params.get('follower_user_id'), 0)
    deleted, _ = PetMember.objects.filter(pet=pet, user_id=target_id).delete()
    if not deleted:
        return fail('成员不存在', 404)
    return ok(True, '已移除')
