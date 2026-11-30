@echo off
chcp 65001 >nul
title parkdocent - 로컬 실행 (팀원용)
cd /d "%~dp0"
rem ============================================================
rem  팀원용 로컬 실행: venv 준비 - 패키지 - migrate - 데이터 넣기 - 서버
rem  사용법: run_local.bat 더블클릭   (포트 바꾸기: run_local.bat 8080)
rem  ngrok / ComfyUI / 캐릭터 워커는 켜지 않아요 (심사용 서버는 팀장 PC)
rem  캐릭터 흐름 테스트: 다른 창에서 python manage.py fake_worker --server http://127.0.0.1:포트
rem ============================================================
set "PORT=%~1"
if "%PORT%"=="" set "PORT=8000"
if not exist "venv\Scripts\activate.bat" echo [준비] venv 만드는 중...
if not exist "venv\Scripts\activate.bat" python -m venv venv
call "venv\Scripts\activate.bat"
echo [1/4] 패키지 확인
pip install -q -r requirements.txt
if not exist ".env" copy ".env.example" ".env" >nul
echo [2/4] DB 준비 (migrate)
python manage.py migrate --noinput
echo [3/4] 데이터 넣기 (구역 - 예측표 - 공연 - 편의시설 - 공휴일)
python manage.py load_zones
python manage.py load_stats
python manage.py load_events
python manage.py load_facilities data/facilities.csv
python manage.py load_holidays 2026 --months 11 12
echo     공휴일에서 키 에러가 나도 나머지는 들어갔어요.
echo [4/4] 서버 켜기: http://127.0.0.1:%PORT%
echo     포트 권한 에러가 나면 run_local.bat 8080 처럼 다른 포트로 실행하세요.
start "" "http://127.0.0.1:%PORT%"
python manage.py runserver %PORT%
pause
