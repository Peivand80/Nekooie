#!/usr/bin/env bash
# پشتیبان‌گیری رمزنگاری‌شده از دیتابیس و فایل‌های رسانه
# نیازمند: کلید عمومی GPG مدیر روی سرور (gpg --import admin_pub.asc) و فایل /root/.pgpass
set -euo pipefail
STAMP=$(date +%Y%m%d-%H%M)
DIR=/var/backups/nekooie
RECIPIENT="${BACKUP_GPG_RECIPIENT:-admin@example.ir}"
KEEP_DAYS=30

pg_dump -h 127.0.0.1 -U nekooie_backup -d nekooie -Fc --no-owner \
  | gpg --batch --yes --trust-model always -r "$RECIPIENT" -e -o "$DIR/db/nekooie-$STAMP.dump.gpg"
tar -C /srv/nekooie -cz media \
  | gpg --batch --yes --trust-model always -r "$RECIPIENT" -e -o "$DIR/media/media-$STAMP.tgz.gpg"

find $DIR/db $DIR/media -type f -mtime +$KEEP_DAYS -delete
find $DIR/wal -type f -mtime +7 -delete
echo "$(date) backup OK: $STAMP"

# انتقال به فضای ذخیره‌سازی دوم (مثلاً Object Storage ابرآروان/پارس‌پک یا سرور دیگر) — توصیه اکید:
# rclone copy $DIR remote:nekooie-backups --max-age 25h
