"""健康记录 /users 之外的 /records 与 /schedules 接口。"""
import logging
from datetime import datetime

from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from care.models import HealthRecord, Schedule
from care.presenters import record_payload, schedule_payload
from core.envelope import fail, ok
from core.permissions import ensure_member, ensure_write
from core.utils import as_float, as_int, paginate, parse_dt
from pets.models import Pet

logger = logging.getLogger(__name__)


def _pet(pet_id):
    """
    根据宠物ID获取宠物信息，并关联查询宠物主人的信息
    参数:
        pet_id (int): 宠物的唯一标识符
    返回:
        Pet: 返回宠物对象，包含关联的owner信息，如果不存在则返回None
    """
    return Pet.objects.select_related('owner').filter(pk=pet_id).first()


def _visible_pet_ids(user):
    """
    获取用户可见的所有宠物ID列表
    参数:
        user: 用户对象，用于查询该用户拥有或被授权查看的宠物
    返回:
        QuerySet: 包含所有可见宠物ID的列表，已去重
    """
    # 使用Q对象构建查询条件，查找用户直接拥有的宠物或用户作为成员的宠物
    # 使用OR操作符(|)组合两个查询条件
    return (
        Pet.objects.filter(Q(owner=user) | Q(members__user=user))
        # 只返回宠物的id字段，并设置为flat=True以返回简单列表而非元组
        .values_list('id', flat=True)
        # 确保结果中没有重复的ID
        .distinct()
    )


# 导入的装饰器用于指定视图支持的HTTP方法，并要求用户认证
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def records(request):
    # 处理GET请求，用于获取健康记录列表
    if request.method == 'GET':
        # 从查询参数中获取宠物ID，并转换为整数，默认为0
        pet_id = as_int(request.query_params.get('pet_id'), 0)
        # 如果指定了宠物ID
        if pet_id:
            # 获取宠物对象
            pet = _pet(pet_id)
            # 如果宠物不存在，返回错误信息
            if pet is None:
                return fail('宠物不存在', 404)
            # 确保用户是该宠物的成员
            ensure_member(pet, request.user)
            # 筛选指定宠物的健康记录
            queryset = HealthRecord.objects.filter(pet_id=pet_id)
        else:
            # 如果未指定宠物ID，获取用户可见的所有宠物的健康记录
            queryset = HealthRecord.objects.filter(pet_id__in=list(_visible_pet_ids(request.user)))

        # 从查询参数中获取记录类型，并转换为大写
        record_type = (request.query_params.get('type') or '').strip()
        # 如果指定了记录类型，筛选相应类型的记录
        if record_type:
            queryset = queryset.filter(type=record_type.upper())
        # 返回分页后的记录列表
        return ok(paginate(queryset, request, record_payload))

    # 处理POST请求，用于创建新的健康记录
    body = request.data or {}
    # 从请求体中获取宠物ID，并转换为整数，默认为0
    pet = _pet(as_int(body.get('pet_id'), 0))
    # 如果宠物不存在，返回错误信息
    if pet is None:
        return fail('宠物不存在', 404)
    # 确保用户有权限写入该宠物的记录
    ensure_write(pet, request.user)

    # 从请求体中获取记录类型，并转换为大写
    record_type = str(body.get('type') or '').strip().upper()
    # 如果未指定记录类型，返回错误信息
    if not record_type:
        return fail('请选择记录类型')

    # 从请求体中获取数值，并转换为浮点数
    value = as_float(body.get('value'), None)
    # 如果指定了数值但格式不正确，返回错误信息
    if body.get('value') not in (None, '') and value is None:
        return fail('数值格式不正确')

    # 从请求体中获取内容或备注
    content = body.get('content')
    if content in (None, ''):
        content = body.get('note')

    # 创建新的健康记录
    record = HealthRecord.objects.create(
        pet=pet,
        type=record_type,
        value=value,
        content=str(content) if content not in (None, '') else None,
        icon=str(body.get('icon') or '').strip() or None,
        record_time=parse_dt(body.get('record_time'), datetime.now()),
    )
    # 记录日志
    logger.info('宠物 %s 新增记录 %s', pet.id, record.id)
    # 返回创建成功的记录信息
    return ok(record_payload(record), '记录成功')


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def schedules(request):
    """
    处理宠物日程的获取和创建请求
    支持GET请求查询日程列表，POST请求创建新日程
    需要用户认证
    """
    if request.method == 'GET':
        # 获取请求中的pet_id参数，转换为整数，默认为0
        pet_id = as_int(request.query_params.get('pet_id'), 0)
        if pet_id:
            # 如果指定了pet_id，获取该宠物信息
            pet = _pet(pet_id)
            if pet is None:
                return fail('宠物不存在', 404)
            # 确保用户是该宠物的成员
            ensure_member(pet, request.user)
            # 根据pet_id筛选日程
            queryset = Schedule.objects.filter(pet_id=pet_id)
        else:
            # 如果未指定pet_id，获取用户可见的所有宠物的日程
            queryset = Schedule.objects.filter(pet_id__in=list(_visible_pet_ids(request.user)))

        # 处理状态筛选
        status = request.query_params.get('status')
        if status not in (None, ''):
            queryset = queryset.filter(status=as_int(status, 0))

        # 日历页按月拉整月数据：month=YYYY-MM
        month = (request.query_params.get('month') or '').strip()
        if month:
            try:
                start = datetime.strptime(month, '%Y-%m')
            except ValueError:
                return fail('month 参数应为 YYYY-MM')
            if start.month == 12:
                end = start.replace(year=start.year + 1, month=1)
            else:
                end = start.replace(month=start.month + 1)
            queryset = queryset.filter(schedule_time__gte=start, schedule_time__lt=end)

        date_from = parse_dt(request.query_params.get('date_from'))
        if date_from:
            queryset = queryset.filter(schedule_time__gte=date_from)
        date_to = parse_dt(request.query_params.get('date_to'))
        if date_to:
            queryset = queryset.filter(schedule_time__lte=date_to)

        return ok(paginate(queryset, request, schedule_payload))

    body = request.data or {}
    pet = _pet(as_int(body.get('pet_id'), 0))
    if pet is None:
        return fail('宠物不存在', 404)
    ensure_write(pet, request.user)

    title = str(body.get('title') or '').strip()
    if not title:
        return fail('请填写日程标题')

    time_text = body.get('schedule_time') or body.get('scheduled_time') or body.get('time')
    schedule_time = parse_dt(time_text)
    if schedule_time is None:
        return fail('提醒时间格式不正确，应为 YYYY-MM-DD HH:MM:SS')

    content = body.get('content')
    if content in (None, ''):
        content = body.get('remark')

    schedule = Schedule.objects.create(
        pet=pet,
        type=str(body.get('type') or HealthRecord.TYPE_CARE).strip().upper() or HealthRecord.TYPE_CARE,
        icon=str(body.get('icon') or '').strip() or None,
        title=title,
        content=str(content) if content not in (None, '') else None,
        schedule_time=schedule_time,
        status=as_int(body.get('status'), Schedule.STATUS_PENDING),
    )
    logger.info('宠物 %s 新增日程 %s', pet.id, schedule.id)
    return ok(schedule_payload(schedule), '添加成功')


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def schedule_status(request):
    body = request.data or {}
    schedule = Schedule.objects.select_related('pet').filter(pk=as_int(body.get('id'), 0)).first()
    if schedule is None:
        return fail('日程不存在', 404)
    ensure_write(schedule.pet, request.user)

    status = as_int(body.get('status'), schedule.status)
    if status not in (Schedule.STATUS_PENDING, Schedule.STATUS_DONE, Schedule.STATUS_CANCELED):
        return fail('状态参数不合法')
    schedule.status = status
    schedule.save(update_fields=['status'])
    return ok(schedule_payload(schedule), '状态已更新')


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def schedule_detail(request, schedule_id):
    schedule = Schedule.objects.select_related('pet').filter(pk=schedule_id).first()
    if schedule is None:
        return fail('日程不存在', 404)
    ensure_write(schedule.pet, request.user)
    schedule.delete()
    return ok(True, '已删除')
