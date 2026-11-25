#!/bin/sh
# Run once per release, before exposing traffic to an upgraded application.
set -eu
case "${1:-}" in
  ""|--first-install) ;;
  *) echo "Usage: sh deploy/arvan/release.sh [--first-install]" >&2; exit 2 ;;
esac
python manage.py check --deploy
python manage.py migrate --noinput
if [ "${1:-}" = "--first-install" ]; then
  python manage.py seed_demo
  python manage.py setup_roles
fi
python manage.py migrate --check
