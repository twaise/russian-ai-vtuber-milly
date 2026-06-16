@echo off
echo Closing python processes...
taskkill /F /IM python.exe
echo Deleting database folders...
rmdir /s /q memory_data
rmdir /s /q memory_db
echo Done! Only now restart the bot.
pause
