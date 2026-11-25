#!/usr/bin/env bash
# بازیابی دیتابیس از نسخه پشتیبان:  bash restore.sh /var/backups/nekooie/db/nekooie-XXXX.dump.gpg
# هشدار: دیتابیس فعلی بازنویسی می‌شود. ابتدا روی سرور آزمایشی تمرین کنید.
set -euo pipefail
FILE="${1:?مسیر فایل پشتیبان}"
read -r -p "دیتابیس nekooie بازنویسی شود؟ (yes/no) " ok; [ "$ok" = "yes" ] || exit 1
systemctl stop nekooie-web nekooie-worker nekooie-beat
gpg -d "$FILE" | sudo -u postgres pg_restore --clean --if-exists -d nekooie
systemctl start nekooie-web nekooie-worker nekooie-beat
echo "✔ بازیابی انجام شد"
