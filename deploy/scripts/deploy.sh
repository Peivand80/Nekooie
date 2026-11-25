#!/usr/bin/env bash
# انتشار نسخه جدید — اجرا روی سرور با root:  bash /srv/nekooie/app/deploy/scripts/deploy.sh
set -euo pipefail
BASE=/srv/nekooie
cd $BASE/app
sudo -u nekooie git pull --ff-only
[ -d $BASE/venv ] || sudo -u nekooie python3 -m venv $BASE/venv
sudo -u nekooie $BASE/venv/bin/pip install --upgrade pip -q
sudo -u nekooie $BASE/venv/bin/pip install -r requirements.txt -q

export DJANGO_SETTINGS_MODULE=config.settings.prod
# پیش از migrate یک نسخه پشتیبان بگیرید
$BASE/app/deploy/scripts/backup.sh
# migrate با کاربر مالک دیتابیس (رمز آن در فایل جداگانه فقط-root)
set -a; . $BASE/app/.env; . /root/.nekooie_owner_env; set +a
sudo -E -u nekooie $BASE/venv/bin/python manage.py migrate --noinput
sudo -u nekooie bash -c "set -a; . $BASE/app/.env; set +a; $BASE/venv/bin/python manage.py collectstatic --noinput -v0"
sudo -u nekooie bash -c "set -a; . $BASE/app/.env; set +a; $BASE/venv/bin/python manage.py check --deploy"
systemctl restart nekooie-web nekooie-worker nekooie-beat
sleep 3
curl -fsS -H "Host: $(grep ^ALLOWED_HOSTS .env | cut -d= -f2 | cut -d, -f1)" http://127.0.0.1:8001/healthz/ && echo " ✔ سایت بالا است"
