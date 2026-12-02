@echo off
call "%~dp0Start.cmd" -Configure %*
exit /b %ERRORLEVEL%
