@echo off
setlocal
set MYSQL_BIN=C:\Program Files\MySQL\MySQL Server 8.4\bin
"%MYSQL_BIN%\mysqladmin.exe" -h 127.0.0.1 -P 3307 -u root shutdown
echo Stopped local MySQL 8.4 on port 3307.
