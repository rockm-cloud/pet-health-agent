# 数据目录在 backend\.mysql-data，和你本机 3306 的 MySQL80 完全隔离，互不影响。
# 首次使用前若 .mysql-data 不存在，请先执行：
#   mysqld --no-defaults --initialize-insecure --basedir=<MySQL安装目录> --datadir=<backend>\.mysql-data

$ErrorActionPreference = 'Stop'
$backend = Split-Path -Parent $MyInvocation.MyCommand.Path
$port = 3306

$listening = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if ($listening) {
    Write-Host "MySQL 已在 $port 端口运行"
    exit 0
}

# 优先复用本机 MySQL 服务安装目录里的 mysqld.exe
$basedir = 'D:\mysql'
$service = Get-CimInstance Win32_Service -Filter "Name='MySQL80'" -ErrorAction SilentlyContinue
if ($service -and $service.PathName -match '"?([^"]+)\\bin\\mysqld\.exe') {
    $basedir = $matches[1]
}

$mysqld = Join-Path $basedir 'bin\mysqld.exe'
$datadir = Join-Path $backend '.mysql-data'
if (-not (Test-Path $mysqld)) { throw "找不到 mysqld.exe: $mysqld" }
if (-not (Test-Path $datadir)) { throw "数据目录不存在: $datadir（请先执行 --initialize-insecure 初始化）" }

Start-Process -FilePath $mysqld -WindowStyle Hidden -ArgumentList @(
    '--no-defaults',
    "--basedir=$basedir",
    "--datadir=$datadir",
    "--port=$port",
    '--bind-address=127.0.0.1',
    '--mysqlx=0',
    '--skip-log-bin',
    "--log-error=$datadir\error.log"
)

Start-Sleep -Seconds 3
if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "MySQL 已启动: 127.0.0.1:$port（数据目录 $datadir）"
} else {
    Write-Host "启动失败，请查看 $datadir\error.log"
}
