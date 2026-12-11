#!/usr/bin/env bash
# SessizSınıf — macOS/Linux başlatma betiği
# Backend: http://127.0.0.1:8000   Frontend: http://localhost:5173
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"

# --- Python seçimi (3.12 > 3.11 > python3) ---
PY=""
for cand in python3.12 python3.11 python3 python; do
  if command -v "$cand" >/dev/null 2>&1; then PY="$cand"; break; fi
done
[ -z "$PY" ] && { echo "[HATA] Python bulunamadı (3.11+ gerekli)."; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "[HATA] Node.js / npm bulunamadı (18+ gerekli)."; exit 1; }

VENV="$ROOT/backend/.venv"
if [ -x "$VENV/bin/python" ]; then VPY="$VENV/bin/python";
elif [ -x "$VENV/Scripts/python.exe" ]; then VPY="$VENV/Scripts/python.exe";  # Git Bash (Windows)
else
  echo "[1/4] Backend sanal ortamı oluşturuluyor ($PY)..."
  "$PY" -m venv "$VENV"
  if [ -x "$VENV/bin/python" ]; then VPY="$VENV/bin/python"; else VPY="$VENV/Scripts/python.exe"; fi
fi

echo "[2/4] Backend bağımlılıkları kuruluyor..."
"$VPY" -m pip install -q --disable-pip-version-check -r "$ROOT/backend/requirements.txt"

echo "[3/4] Frontend bağımlılıkları kuruluyor..."
if [ ! -d "$ROOT/frontend/node_modules" ]; then (cd "$ROOT/frontend" && npm install --no-audit --no-fund); fi

echo "[4/4] Sunucular başlatılıyor..."
(cd "$ROOT/backend" && exec "$VPY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000) &
BACK=$!
(cd "$ROOT/frontend" && exec npm run dev) &
FRONT=$!
trap 'echo; echo "Durduruluyor..."; kill $BACK $FRONT 2>/dev/null || true' INT TERM EXIT

echo ""
echo "  Backend : http://127.0.0.1:8000/docs"
echo "  Frontend: http://localhost:5173"
echo "  Durdurmak için Ctrl+C"
wait
