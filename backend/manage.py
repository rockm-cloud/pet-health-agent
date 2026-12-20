#!/usr/bin/env python
"""Django 命令行入口：python manage.py runserver / migrate / seed_demo"""
import os
import sys


def main():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            '无法导入 Django，请先在 PyCharm 里为 backend 目录创建虚拟环境并安装 requirements.txt'
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
