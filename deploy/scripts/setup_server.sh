#!/usr/bin/env bash
# ============================================================================
#  راه‌اندازی اولیه VPS (Ubuntu 24.04 LTS) برای سایت طلای نکویی
#  اجرا با کاربر root:   bash deploy/scripts/setup_server.sh example.ir admin@example.ir
# ============================================================================
set -euo pipefail
DOMAIN="${1:?دامنه را وارد کنید}"
EMAIL="${2:?ایمیل برای گواهی SSL را وارد کنید}"
APP_USER=nekooie
BASE=/srv/nekooie

echo ">> به‌روزرسانی سیستم"
apt-get update && apt-get -y upgrade
apt-get install -y python3 python3-venv python3-dev build-essential libpq-dev git \
    postgresql postgresql-contrib redis-server nginx certbot python3-certbot-nginx \
    ufw fail2ban unattended-upgrades gnupg rsync curl

echo ">> به‌روزرسانی امنیتی خودکار"
dpkg-reconfigure -f noninteractive unattended-upgrades

echo ">> کاربر سرویس (بدون دسترسی ورود)"
id -u $APP_USER &>/dev/null || adduser --system --group --home $BASE --shell /usr/sbin/nologin $APP_USER
mkdir -p $BASE/{app,media} /var/log/nekooie /var/lib/nekooie /var/backups/nekooie/{db,wal,media} /var/www/certbot
chown -R $APP_USER:$APP_USER $BASE /var/log/nekooie /var/lib/nekooie
chown -R postgres:postgres /var/backups/nekooie/wal
chmod 750 $BASE /var/backups/nekooie

echo ">> فایروال: فقط SSH، HTTP، HTTPS"
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo ">> سخت‌سازی SSH (ابتدا کلید SSH خود را اضافه کرده باشید!)"
sed -i 's/^#\?PasswordAuthentication .*/PasswordAuthentication no/' /etc/ssh/sshd_config
sed -i 's/^#\?PermitRootLogin .*/PermitRootLogin prohibit-password/' /etc/ssh/sshd_config
systemctl reload ssh || systemctl reload sshd

echo ">> fail2ban"
cp "$(dirname "$0")/../fail2ban/nekooie.local" /etc/fail2ban/jail.d/nekooie.local
systemctl enable --now fail2ban && systemctl restart fail2ban

echo ">> Redis فقط محلی و با رمز"
REDIS_PW=$(openssl rand -hex 24)
sed -i 's/^bind .*/bind 127.0.0.1 ::1/' /etc/redis/redis.conf
sed -i "s/^# *requirepass .*/requirepass $REDIS_PW/" /etc/redis/redis.conf
grep -q "^requirepass" /etc/redis/redis.conf || echo "requirepass $REDIS_PW" >> /etc/redis/redis.conf
systemctl restart redis-server
echo "   رمز Redis: $REDIS_PW  (در .env به‌صورت redis://:$REDIS_PW@127.0.0.1:6379/0)"

echo ">> PostgreSQL"
PGVER=$(ls /etc/postgresql | sort -V | tail -1)
cp "$(dirname "$0")/../postgres/postgresql-nekooie.conf" /etc/postgresql/$PGVER/main/conf.d/nekooie.conf
systemctl restart postgresql
echo "   اکنون فایل deploy/postgres/01-create-db.sql را ویرایش و اجرا کنید:"
echo "   sudo -u postgres psql -f deploy/postgres/01-create-db.sql"

echo ">> Nginx + SSL"
cp "$(dirname "$0")/../nginx/nekooie-proxy.conf" /etc/nginx/snippets/nekooie-proxy.conf
sed "s/example.ir/$DOMAIN/g" "$(dirname "$0")/../nginx/nekooie.conf" > /etc/nginx/sites-available/nekooie.conf
# مرحله اول: فقط HTTP برای گرفتن گواهی
cat > /etc/nginx/sites-available/nekooie-bootstrap.conf <<NGX
server { listen 80; server_name $DOMAIN www.$DOMAIN;
  location /.well-known/acme-challenge/ { root /var/www/certbot; }
  location / { return 200 'ok'; } }
NGX
rm -f /etc/nginx/sites-enabled/default
ln -sf /etc/nginx/sites-available/nekooie-bootstrap.conf /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx
certbot certonly --webroot -w /var/www/certbot -d "$DOMAIN" -d "www.$DOMAIN" --email "$EMAIL" --agree-tos -n
rm /etc/nginx/sites-enabled/nekooie-bootstrap.conf
ln -sf /etc/nginx/sites-available/nekooie.conf /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx

echo ">> سرویس‌های systemd"
cp "$(dirname "$0")"/../systemd/*.service /etc/systemd/system/
systemctl daemon-reload

echo ">> زمان‌بندی پشتیبان‌گیری شبانه (ساعت ۳:۳۰ بامداد)"
cat > /etc/cron.d/nekooie-backup <<CRON
30 3 * * * root /srv/nekooie/app/deploy/scripts/backup.sh >> /var/log/nekooie/backup.log 2>&1
CRON

echo "✔ راه‌اندازی پایه تمام شد. ادامه مراحل در docs/GUIDE_FA.md (بخش استقرار)."
