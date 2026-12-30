@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe
if not exist "%PY%" set PY=python
set GIT=%LOCALAPPDATA%\Programs\MinGit\cmd\git.exe
if not exist "%GIT%" set GIT=git

echo [1/4] GitHub 최신 데이터 받아오는 중...
"%GIT%" pull --rebase origin main

echo [2/4] 농구(이현중·G리그·NBA) 최신 경기 및 기록 업데이트 중...
"%PY%" -c "from collector import basketball, supplements, run_all, common; cfg=common.load(common.ROOT/'config'/'config.json'); basketball.run(cfg); supplements.basketball(cfg); old=common.load(common.DATA/'index.json',{}) or {}; st=old.get('status',{}); st['basketball']={'ok':True,'at':common.now()}; run_all.build_index(cfg, st)"
if errorlevel 1 (
  echo [오류] 농구 업데이트 중 문제가 발생했습니다.
  pause
  exit /b 1
)

echo [3/4] GitHub에 업로드 중...
"%GIT%" add web/data cache
"%GIT%" diff --cached --quiet
if errorlevel 1 (
  "%GIT%" commit -m "내 PC 농구 최신 경기 갱신"
  "%GIT%" push origin main
  echo [4/4] 완료! 잠시 후 앱을 새로고침하세요.
) else (
  echo [4/4] 새로 바뀐 농구 기록이 없습니다.
)
pause
