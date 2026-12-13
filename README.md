# Student Record Management System (SRMS)

## 1. Project Introduction

The **Student Record Management System (SRMS)** is a production-ready web application built with **Django 5.2 LTS** and **MySQL 8** for managing student profiles, academic structures, curriculum allocations, attendance, examinations, results, and analytics in an **Arts and Science College** (supporting Undergraduate and Postgraduate programmes).

## 2. Features

- **Role-Based Access Control (5 Roles)**: Super Administrator, College Administrator, Department Head, Faculty, and Student with dedicated login portals, login rate limiting, password reset, and immutable Audit Logs.
- **Arts & Science Academic Catalogue**: 8 Departments, 10 UG Programmes, 10 PG Programmes, and 13 core/elective/skill-based subjects with flexible multi-programme curriculum mapping.
- **Student Management & Enrolment**: Personal, academic, and parent/guardian records, profile photo uploads, auto-generated register numbers, duplicate prevention, semester enrolments, and semester promotion/graduation workflows.
- **Attendance Management**: Daily Present/Absent/On Duty/Leave tracking, duplicate prevention per `(student, subject, date)`, percentage calculation `(Present / Total Conducted) * 100`, and threshold status indicators.
- **Examinations & Results**: Internal, Model, and Semester examinations, configurable grading rules, marks bounds validation, faculty-authorized entry, administrative result publication, and printable marksheets.
- **Live MySQL Dashboard & Reports**: 8 KPI summary cards, 6 Chart.js charts, global student search, printable reports, and **CSV / Excel (XLSX) / PDF** exports.
- **REST API**: Read & analytics endpoints under `/api/v1/` powered by Django REST Framework.

## 3. Technology Stack

- **Backend**: Python 3.12+, Django 5.2 LTS, Django REST Framework, PyMySQL / mysqlclient
- **Database**: MySQL 8.0+ (`utf8mb4`)
- **Frontend**: HTML5, CSS3, JavaScript (ES6+), Bootstrap 5.3, Bootstrap Icons, Chart.js 4
- **Exports**: `openpyxl` (XLSX), `reportlab` (PDF), Python `csv`
- **Deployment**: Gunicorn, Nginx, Docker, Docker Compose, WhiteNoise

## 4. System Requirements

- Python 3.12+
- MySQL Server 8.0+ (or Docker Desktop with Docker Compose)
- Git and Visual Studio Code (recommended for Windows 11 local development)

## 5. Installation Instructions (Windows 11 Local Development)

Open Command Prompt or VS Code Terminal in the project root directory:

```cmd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements\development.txt
```

## 6. MySQL Setup

1. Ensure **MySQL Server 8.x** is running on `127.0.0.1:3306` (e.g. Windows service `MySQL84`).
2. Connect to MySQL as `root` and create the database and application user:

```sql
CREATE DATABASE srms_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'srms_user'@'localhost' IDENTIFIED BY 'your_strong_password';
CREATE USER 'srms_user'@'127.0.0.1' IDENTIFIED BY 'your_strong_password';
GRANT ALL PRIVILEGES ON srms_db.* TO 'srms_user'@'localhost';
GRANT ALL PRIVILEGES ON srms_db.* TO 'srms_user'@'127.0.0.1';
FLUSH PRIVILEGES;
```

*(Note: If MySQL is not installed locally, use the Docker Compose setup in Section 13 to start MySQL 8.4 automatically.)*

## 7. Environment Configuration

Copy `.env.example` to `.env` and update your secret key and MySQL credentials:

```cmd
copy .env.example .env
```

Key variables in `.env`:
- `DJANGO_SETTINGS_MODULE=config.settings.development`
- `SECRET_KEY=<generate-a-long-random-string>`
- `DB_NAME=srms_db`
- `DB_USER=srms_user`
- `DB_PASSWORD=<your_strong_password>`
- `DB_HOST=127.0.0.1`
- `DB_PORT=3306`

## 8. Database Migrations

```cmd
python manage.py check
python manage.py makemigrations
python manage.py migrate
```

## 9. Seed Data Instructions

Populate the 8 departments, 10 UG programmes, 10 PG programmes, 13 mandatory subjects, academic years, semesters, curriculum allocations, and sample records safely (idempotent):

```cmd
python manage.py seed_data
```

## 10. Administrator Creation

Create a Super Administrator interactively (never hardcode production passwords):

```cmd
python manage.py createsuperuser
```

For local demonstration, the created superuser automatically receives the `Super Administrator` role and Django Group permissions.

## 11. How to Run the Project

```cmd
.venv\Scripts\activate
python manage.py runserver
```

Access the application at `http://127.0.0.1:8000/`.
- Unified Login: `/accounts/login/`
- Admin / HOD Portal: `/accounts/login/admin/`
- Faculty Portal: `/accounts/login/faculty/`
- Student Portal: `/accounts/login/student/`

## 12. Testing Instructions

Ensure the MySQL user has permission to create the test database (`test_srms_db`) or grant `ALL PRIVILEGES ON *.*` in local dev, then run:

```cmd
python manage.py test
```

## 13. Docker Deployment

```bash
cp .env.example .env
# Edit .env with production SECRET_KEY, DB_PASSWORD, MYSQL_ROOT_PASSWORD, ALLOWED_HOSTS
docker compose up -d --build
docker compose exec web python manage.py seed_data
docker compose exec web python manage.py createsuperuser
```

## 14. Production Deployment

See [docs/deployment_guide.md](docs/deployment_guide.md) and [docs/database_design.md](docs/database_design.md) for Linux Gunicorn + Nginx + HTTPS + MySQL backup procedures and the Mermaid ER diagram.

## 15. Troubleshooting

- **`Access denied for user` when running `python manage.py test`**: Django creates a `test_<DB_NAME>` database during testing. Grant `GRANT ALL PRIVILEGES ON test_srms_db.* TO 'srms_user'@'127.0.0.1';` or `GRANT ALL PRIVILEGES ON *.*` for local dev.
- **Static files missing in production**: Run `python manage.py collectstatic --noinput` or verify Nginx volume mounts.
- **PyMySQL / cryptography error**: Ensure `cryptography` is installed (`pip install -r requirements/base.txt`) for MySQL 8 `caching_sha2_password` authentication.
