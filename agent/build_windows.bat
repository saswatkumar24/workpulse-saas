@echo off
setlocal
pip install -r requirements-win.txt
pyinstaller --noconsole --onefile --name WorkPulseAgent agent.py
echo Built dist\WorkPulseAgent.exe
