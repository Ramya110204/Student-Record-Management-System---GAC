@echo off
setlocal
set MYSQL_BIN=C:\Program Files\MySQL\MySQL Server 8.4\bin
set DATA_DIR=%~dp0..\mysql_data

if not exist "%DATA_DIR%\mysql" (
    echo Initializing local MySQL 8.4 data directory in "%DATA_DIR%"...
    mkdir "%DATA_DIR%" 2>nul
    "%MYSQL_BIN%\mysqld.exe" --initialize-insecure --datadir="%DATA_DIR%"
)

echo Starting project-local MySQL 8.4 on 127.0.0.1:3307...
start "SRMS MySQL 8.4" /B "%MYSQL_BIN%\mysqld.exe" --datadir="%DATA_DIR%" --port=3307 --bind-address=127.0.0.1 --mysqlx=0
ping -n 3 127.0.0.1 >nul
echo MySQL 8.4 started on port 3307.
