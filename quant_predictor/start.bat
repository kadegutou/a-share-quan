@echo off
REM ============================================================
REM  Quant Prediction System - Start all services
REM
REM  FastAPI backend (port 8000) + React frontend (port 5173)
REM  Open http://localhost:5173 in browser
REM ============================================================

cd /d "%~dp0"

echo [1/2] Starting FastAPI backend (port 8000)...
start "QuantBackend" cmd /k "python -m uvicorn api:app --host 0.0.0.0 --port 8000"

echo [2/2] Starting React frontend (port 5173)...
start "QuantFrontend" cmd /k "cd frontend && npm run dev -- --host"

echo.
echo ============================================================
echo   Backend:  http://localhost:8000/docs
echo   Frontend: http://localhost:5173
echo ============================================================
echo.
echo   Close the terminal windows to stop services.
echo ============================================================
pause
