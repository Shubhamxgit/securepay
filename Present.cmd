@echo off
cd /d "%~dp0"
call mvnw.cmd spring-boot:run "-Dspring-boot.run.profiles=presentation"
if errorlevel 1 pause
