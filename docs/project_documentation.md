# Project Documentation — Student Record Management System (SRMS)

## 1. Overview

SRMS is a full-stack Django 5.2 LTS and MySQL 8 web application tailored for an **Arts and Science College** supporting Undergraduate (UG) and Postgraduate (PG) programmes.

## 2. Role-Based Access Control (RBAC)

| Role | Scope & Permissions |
| :--- | :--- |
| **Super Administrator** | Full system access, user management, audit logs, system settings, all academic & student modules |
| **College Administrator** | Manage students, departments, programmes, faculty, academic years, semesters, enrolments, examinations, result publication, reports |
| **Department Head** | View department students & faculty, manage department subjects & curriculum, mark/view attendance & marks, view department reports |
| **Faculty** | View assigned students, mark/correct attendance for assigned subjects, enter/update marks for assigned subjects, view subject reports |
| **Student** | View personal profile, enrolled programme & subjects, personal attendance summary, published examination results & academic history |

## 3. REST API Endpoints

All API endpoints require session authentication and respect role-based scoping:

- `GET /api/v1/departments/` — List active departments
- `GET /api/v1/programmes/` — Filterable by `department`, `academic_level`
- `GET /api/v1/subjects/` — Filterable by `primary_department`, `academic_level`, `subject_type`
- `GET /api/v1/students/` — Role-scoped student list with search and filters
- `GET /api/v1/dashboard/stats/` — Live MySQL KPI summary and Chart.js datasets
- `GET /health/` — Health check verifying application and MySQL connectivity
