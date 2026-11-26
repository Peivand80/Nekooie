# Shared production image for the Django web process, migrations and Celery.
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends libpq5 curl && rm -rf /var/lib/apt/lists/*
RUN useradd --system --create-home --uid 10001 nekooie
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY --chown=nekooie:nekooie . .
RUN mkdir -p /app/staticfiles /app/media /var/log/nekooie \
    && DJANGO_SETTINGS_MODULE=config.settings.base python manage.py collectstatic --noinput -v0 \
    && chown -R nekooie:nekooie /app/staticfiles /app/media /var/log/nekooie \
    && chmod -R a+rX /app/staticfiles
USER nekooie
ENV DJANGO_SETTINGS_MODULE=config.settings.prod WEB_CONCURRENCY=2
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=5s CMD curl -fsS -H "Host: localhost" -H "X-Forwarded-Proto: https" http://127.0.0.1:8001/healthz/ | grep -q '"ok"'
CMD ["gunicorn", "-c", "deploy/gunicorn.conf.py", "--bind", "0.0.0.0:8001", "config.wsgi"]