@echo off
REM SessizSinif - Windows baslatma betigi
REM Backend: http://127.0.0.1:8000   Frontend: http://localhost:5173
setlocal
chcp 65001 >nul
cd /d "%~dp0"

REM --- Python secimi (3.12 > 3.11 > python) ---
set "PY="
py -3.12 -c "import sys" >nul 2>nul && set "PY=py -3.12"
if not defined PY py -3.11 -c "import sys" >nul 2>nul && set "PY=py -3.11"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY (
  echo [HATA] Python bulunamadi. Python 3.11 veya 3.12 kurun.
  pause
  exit /b 1
)
where npm >nul 2>nul || (
  echo [HATA] Node.js / npm bulunamadi. Node.js 18+ kurun.
  pause
  exit /b 1
)

echo [1/4] Backend sanal ortami hazirlaniyor...
if not exist "backend\.venv\Scripts\python.exe" (
  %PY% -m venv backend\.venv || (echo [HATA] venv olusturulamadi & pause & exit /b 1)
)
echo [2/4] Backend bagimliliklari kuruluyor...
"backend\.venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r backend\requirements.txt || (echo [HATA] pip install basarisiz & pause & exit /b 1)

echo [3/4] Frontend bagimliliklari kuruluyor...
pushd frontend
if not exist "node_modules" (
  call npm install --no-audit --no-fund || (echo [HATA] npm install basarisiz & popd & pause & exit /b 1)
)
popd

echo [4/4] Sunucular baslatiliyor...
start "SessizSinif Backend (8000)" cmd /k "cd /d "%~dp0backend" && .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
start "SessizSinif Frontend (5173)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo Sunucular aciliyor; tarayici birkac saniye icinde acilacak...
ping -n 7 127.0.0.1 >nul
start "" http://localhost:5173
echo.
echo  Backend : http://127.0.0.1:8000/docs
echo  Frontend: http://localhost:5173
echo  Durdurmak icin acilan iki pencereyi kapatin.
endlocal
