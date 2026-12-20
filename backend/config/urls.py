"""路由表：路径与 mock_server.py 完全一致，全部不带尾斜杠。"""
from django.contrib import admin
from django.urls import path

from accounts import views as accounts_views
from care import views as care_views
from pets import views as pets_views
from storage import views as storage_views

urlpatterns = [
    path('admin/', admin.site.urls),

    # 账号
    path('users/login', accounts_views.login),
    path('users/register', accounts_views.register),
    path('users/logout', accounts_views.logout),
    path('users/user-info', accounts_views.user_info),
    path('users/me', accounts_views.user_info),

    # 宠物：list 必须在 <int:pet_id> 之前
    path('pet/list', pets_views.pet_list),
    path('pet', pets_views.pet_create),
    path('pet/<int:pet_id>', pets_views.pet_detail),

    # 家庭成员
    path('followers', pets_views.followers),
    path('follow', pets_views.follow),

    # 健康记录与日程
    path('records', care_views.records),
    path('schedules/status', care_views.schedule_status),
    path('schedules', care_views.schedules),
    path('schedules/<int:schedule_id>', care_views.schedule_detail),

    # 图片上传与读取
    path('upload', storage_views.upload),
    path('img/<str:filename>', storage_views.image_by_name),
    path('icons/<str:filename>', storage_views.icon_by_name),
]
