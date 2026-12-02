@echo off
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe

echo ==== %date% %time% ==== >> data\run.log
%PY% -m pipeline.store  >> data\run.log 2>&1
%PY% -m pipeline.detect >> data\run.log 2>&1
%PY% -m pipeline.normalize >> data\run.log 2>&1
%PY% -m pipeline.classify >> data\run.log 2>&1
%PY% -m pipeline.export >> data\run.log 2>&1