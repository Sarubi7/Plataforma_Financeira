#!/usr/bin/env bash
# Roda uma vez, quando o Codespace é criado: instala dependências, cria o banco e gera o build do frontend.
set -e
cd "$(dirname "$0")/.."
pip install --upgrade pip
pip install -r backend/requirements.txt
cd backend
[ -f .env ] || cp .env.example .env
alembic upgrade head
cd ../frontend
npm ci || npm install
npm run build
