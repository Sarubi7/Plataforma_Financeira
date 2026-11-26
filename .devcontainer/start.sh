#!/usr/bin/env bash
# Roda a cada vez que o Codespace liga: sobe backend (8000) e frontend (3000).
# Na primeira vez, popula a base inteira em segundo plano (~20-30 min).
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/logs"
cd "$ROOT/backend"

if [ ! -f .bootstrap_done ]; then
  # Na carga inicial, desliga o auto-refresh do startup para não concorrer com ela.
  export PIF_AUTO_REFRESH_ON_STARTUP_HOURS=0
  setsid nohup bash -c "
    set -e
    python -m scripts.manage build-universe
    python -m scripts.manage refresh-all
    python -m scripts.manage refresh-fundamentals
    python -m scripts.manage refresh-fii
    python -m scripts.manage refresh-cvm
    python -m scripts.manage refresh-asset-info
    python -m scripts.manage refresh-valuation
    touch .bootstrap_done
    echo 'CARGA INICIAL CONCLUIDA'
  " > "$ROOT/logs/carga-inicial.log" 2>&1 &
  echo "Carga inicial rodando em segundo plano, ~20-30 min (acompanhe: tail -f logs/carga-inicial.log)"
fi

setsid nohup python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 > "$ROOT/logs/api.log" 2>&1 &
cd "$ROOT/frontend"
setsid nohup npm start -- -p 3000 > "$ROOT/logs/frontend.log" 2>&1 &
echo "Plataforma subindo: abra a porta 3000 na aba PORTS."
