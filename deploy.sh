#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
test "$root" = /srv/homelab/2n-idf || { echo "Chemin VPS2 inattendu"; exit 1; }
test -f "$root/.env" || { echo "Créer .env depuis .env.example (PRIM)"; exit 1; }
install -d -m 0750 -o 10001 -g 10001 /srv/datalab/2n-idf
docker network inspect web >/dev/null
docker compose --project-directory "$root" -f "$root/compose.yml" config --quiet
docker compose --project-directory "$root" -f "$root/compose.yml" up -d --build --wait --wait-timeout 90
