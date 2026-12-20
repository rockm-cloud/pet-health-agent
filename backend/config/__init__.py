# Windows 上 mysqlclient 需要编译工具链，这里用纯 Python 的 PyMySQL 顶替 MySQLdb。
import pymysql

pymysql.install_as_MySQLdb()
