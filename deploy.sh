#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
docker compose version
if [ ! -e .env ]; then
    secret=$(openssl rand -hex 32)
    printf 'DB_PASSWORD=%s\n' "$secret" > .env
fi
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300
docker compose exec -T web python evaluate.py
