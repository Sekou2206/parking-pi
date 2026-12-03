#!/usr/bin/env bash
cd "$(dirname "$0")"
PORT="${PORT:-8000}"
IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
[ -z "$IP" ] && IP="$(ipconfig getifaddr en0 2>/dev/null)"
[ -d .venv ] && . .venv/bin/activate
echo ""
echo "  Parking Live démarre"
echo "  Ouvre  http://${IP:-localhost}:${PORT}  dans ton navigateur"
echo "  Ctrl+C pour arrêter"
echo ""
exec python3 -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --log-level warning
