# Deployment & Operations Guide

## 1. Docker Compose Production Deployment (Linux / Server)

1. Copy `.env.example` to `.env` and set strong values for `SECRET_KEY`, `DB_PASSWORD`, `MYSQL_ROOT_PASSWORD`, `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS`.
2. Set `DJANGO_SETTINGS_MODULE=config.settings.production` and `DEBUG=False` in `.env` (for HTTP-only local Docker testing without TLS termination, set `SECURE_SSL_REDIRECT=False`, `SESSION_COOKIE_SECURE=False`, `CSRF_COOKIE_SECURE=False`).
3. Build and start services:
   ```bash
   docker compose up -d --build
   ```
4. Seed initial Arts & Science academic catalog:
   ```bash
   docker compose exec web python manage.py seed_data
   ```
5. Create the Super Administrator interactively:
   ```bash
   docker compose exec web python manage.py createsuperuser
   ```

## 2. Linux Bare-Metal Deployment (Gunicorn + Nginx + MySQL 8)

1. Provision MySQL 8 database and user (`utf8mb4`).
2. Create Python 3.12 virtualenv and install `requirements/production.txt`.
3. Configure `.env` with `DJANGO_SETTINGS_MODULE=config.settings.production`.
4. Run migrations and collect static files:
   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   ```
5. Run Gunicorn behind Nginx (`gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3`).
6. Enable HTTPS via Let's Encrypt / Certbot on Nginx.

## 3. MySQL Backup & Restore

### Backup (Docker)
```bash
docker compose exec db mysqldump -u root -p"${MYSQL_ROOT_PASSWORD}" srms_db > srms_backup_$(date +%F).sql
```

### Backup (Local Windows / Linux MySQL)
```bash
mysqldump -u srms_user -p srms_db > srms_backup.sql
```

### Restore
```bash
mysql -u srms_user -p srms_db < srms_backup.sql
```
