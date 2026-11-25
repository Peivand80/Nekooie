# پیکربندی Gunicorn — اجرا: gunicorn -c deploy/gunicorn.conf.py config.wsgi
import multiprocessing
import os

bind = "127.0.0.1:8001"                       # فقط محلی؛ Nginx جلوی آن است
workers = int(os.getenv("WEB_CONCURRENCY", min(multiprocessing.cpu_count() * 2 + 1, 9)))
worker_class = "gthread"
threads = 2
timeout = 60
graceful_timeout = 30
keepalive = 5
max_requests = 2000                           # جلوگیری از نشت حافظه
max_requests_jitter = 200
limit_request_line = 4094
limit_request_fields = 100
forwarded_allow_ips = "127.0.0.1"
accesslog = "-"
errorlog = "-"
loglevel = "info"
