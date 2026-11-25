-- اجرا با کاربر postgres:  sudo -u postgres psql -f deploy/postgres/01-create-db.sql
-- رمزها را عوض کنید! (همان POSTGRES_PASSWORD در .env)

-- مالک جداول (فقط برای migrate استفاده می‌شود)
CREATE ROLE nekooie_owner LOGIN PASSWORD 'CHANGE_ME_OWNER' NOSUPERUSER NOCREATEDB NOCREATEROLE;
-- کاربر برنامه (حداقل دسترسی: فقط خواندن/نوشتن داده)
CREATE ROLE nekooie_app LOGIN PASSWORD 'CHANGE_ME_APP' NOSUPERUSER NOCREATEDB NOCREATEROLE;
-- کاربر پشتیبان‌گیری (فقط خواندنی)
CREATE ROLE nekooie_backup LOGIN PASSWORD 'CHANGE_ME_BACKUP' NOSUPERUSER;

CREATE DATABASE nekooie OWNER nekooie_owner ENCODING 'UTF8' TEMPLATE template0;
\c nekooie
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO nekooie_owner;
GRANT USAGE ON SCHEMA public TO nekooie_app, nekooie_backup;

-- جداولی که مالک در آینده می‌سازد به‌طور خودکار به کاربر برنامه داده شود
ALTER DEFAULT PRIVILEGES FOR ROLE nekooie_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO nekooie_app;
ALTER DEFAULT PRIVILEGES FOR ROLE nekooie_owner IN SCHEMA public
  GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO nekooie_app;
ALTER DEFAULT PRIVILEGES FOR ROLE nekooie_owner IN SCHEMA public
  GRANT SELECT ON TABLES TO nekooie_backup;
ALTER DEFAULT PRIVILEGES FOR ROLE nekooie_owner IN SCHEMA public
  GRANT SELECT ON SEQUENCES TO nekooie_backup;

-- محدودیت‌های ایمنی برای کاربر برنامه
ALTER ROLE nekooie_app SET statement_timeout = '15s';
ALTER ROLE nekooie_app SET idle_in_transaction_session_timeout = '60s';
ALTER ROLE nekooie_app CONNECTION LIMIT 60;
