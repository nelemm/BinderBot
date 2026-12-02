@echo off
rem Runs the bot on Windows. Uses token.txt if present, otherwise asks for the token.
cd /d "%~dp0"
if not exist token.txt set /p DISCORD_TOKEN=Paste your Discord bot token, then press Enter: 
py bot_bts_sio.py
pause
