# SmartCruit — Automated Job Scraping, Fair Interview Scheduling & Recruitment System

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-Web%20Framework-092E20?style=for-the-badge&logo=django&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite%20%2F%20PostgreSQL-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![BeautifulSoup](https://img.shields.io/badge/Scraping-BeautifulSoup4%20%2B%20PyPDF-4B8BBE?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)

**SmartCruit** is a full-stack, dual-portal Job Recruitment System built with **Python & Django**. It automates extracting job advertisements from **Webpages, PDFs, and CSV files**, lets candidates apply with validated resumes, enforces **fair, category-locked interview auto-scheduling**, and dispatches **automated asynchronous email notifications** with live status tracking.

---

## Key Features

### Admin Portal (RBAC Protected)
- **Multi-Source Job Extractor (CSV / PDF / Webpage URL):**
  - Upload structured `.csv` files (with a built-in downloadable sample template).
  - Extract job listings from `.pdf` documents via `pypdf`.
  - Scrape live job boards using `requests` + `BeautifulSoup4` (includes a built-in `/demo-job-board/` target for reliable offline/viva demos).
- **Human-in-the-Loop Preview & Duplicate Validation:**
  - Extracted listings open in an **editable staging table** before going live.
  - Automatically detects and skips duplicate postings `(company_name, job_title, application_deadline)` and records import metrics in `ImportBatch`.
- **Category-Locked Slots & One-Click "Auto-Schedule All":**
  - Create interview slots strictly locked to a **single Job Category** with live capacity progress bars.
  - Run **Auto-Schedule All** in First-Come, First-Served (FCFS) order while strictly enforcing **1 interview chance per applicant per category** and slot capacity limits.
- **Candidate Review, Resume Viewer & Email Logs:**
  - Filter applicants by status (`Applied`, `Shortlisted`, `Selected`, `Rejected`), open uploaded `.pdf`/`.docx` resumes, and trigger selection/rejection decisions in one click.
  - Background threaded email dispatch (zero UI freeze) with full `Notification` delivery logs (`SENT` / `FAILED`), a built-in **Email Viewer**, and a **Retry Failed Email** button.
- **Analytics Dashboard & CSV Reports:**
  - Live animated KPI counters and one-click **Export Interview Schedule CSV** & **Export Selected Candidates CSV** downloads.

### Client (Applicant) Portal
- **Secure Registration & Resume Validation:**
  - Unique email enforcement, encrypted password storage, and strict resume validation (`.pdf` or `.docx` only, max **5 MB**).
- **Live Active Job Board:**
  - Automatically hides jobs whose `application_deadline` has passed.
  - Real-time keyword search, category filter pills, and **`✓ Applied`** indicators.
- **Duplicate-Proof Application Flow:**
  - Database-enforced unique constraint prevents duplicate applications to the same job; supports updating resumes per application.
- **Real-Time Applicant Status Tracker:**
  - Visual 3-step progress tracker (*Applied → Interview Scheduled → Final Decision*), displaying exact interview slot date/time and direct access to received notification emails.

### Immersive UI / UX
- **Persistent Light & Dark Mode** with zero-flash theme initialization.
- **Smooth Page Transitions** and `IntersectionObserver` **Scroll-Reveal Animations**.
- Animated active-tab underlines, scroll progress indicator, and responsive glassmorphic layout.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Backend** | Python 3, Django (ORM, Auth, RBAC, Templates) |
| **Scraping & Parsing** | `BeautifulSoup4`, `requests`, `pypdf`, Python `csv` |
| **Database** | SQLite (Development) / PostgreSQL-ready |
| **Email Automation** | Async Python `threading` + Brevo HTTPS API (`.env`) with Local Inbox Fallback |
| **Frontend** | HTML5, Custom CSS3 (Light/Dark Variables & Animations), Vanilla JavaScript |

---

## Project Structure

```text
SmartCruit/
├── manage.py
├── requirements.txt
├── .gitignore
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── recruitment/
    ├── models.py                  # Normalized 8-table ERD schema + constraints
    ├── urls.py                    # Public, Client & Admin routes
    ├── views.py                   # RBAC views, extraction workflow, CSV reports
    ├── services/
    │   ├── extractor.py           # CSV, PDF & Web URL scraper/parser
    │   ├── scheduler.py           # Category-locked FCFS Auto-Scheduler
    │   └── email_service.py       # Async Brevo API + Local Inbox fallback
    ├── static/recruitment/
    │   ├── css/style.css          # Light/Dark themes, page & scroll animations
    │   └── js/app.js              # Theme toggle, transitions, scroll reveal, filters
    └── templates/recruitment/
        ├── base.html
        ├── home.html
        ├── demo_job_board.html
        ├── email_viewer.html
        ├── auth/                  # login.html, register.html
        ├── client/                # job_list.html, apply.html, status_tracker.html
        └── admin_portal/          # dashboard.html, import_jobs.html, schedule.html, applicants.html