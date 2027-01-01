<div align="center">
  <img src="assets/smartcruit-logo.svg" alt="SmartCruit Logo" width="360" />

  **A smarter, structured approach to recruitment management**

  Automated job ingestion · Candidate management · Employer hiring · College/consultant coordination · Interview scheduling

  [![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)](https://www.python.org/)
  [![Django](https://img.shields.io/badge/Django-Backend-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
  [![Database](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
  [![License](https://img.shields.io/badge/License-See%20LICENSE-blue)](LICENSE)

  [Overview](#overview) · [Features](#features) · [Architecture](#system-architecture) · [DFDs](#data-flow-diagrams) · [ERD](#entity-relationship-diagram) · [Installation](#installation-and-setup)
</div>

---

## 📌 Overview

**SmartCruit** is a Django-based recruitment management platform that brings job discovery, job ingestion, candidate intake, eligibility checking, application review, interview coordination and recruitment communication into one organised workflow.

The platform supports four operational roles:

| Role | Main responsibilities |
|---|---|
| Administrator | Manages jobs and imports, consultant/employer approvals, eligibility criteria, interview slots, candidate decisions and reports. |
| Employer | Registers an organisation, completes verification, creates company-owned job postings and reviews applications for those jobs. |
| Consultant | Manages college-linked student records, imports student data, maintains consent records and coordinates eligible bulk applications. |
| Applicant / Student | Explores available opportunities, submits applications and resumes through the applicant workflow, and tracks recruitment progress. |

Consultant-managed student records can exist without an individual Django login account. Applicant accounts are optional at the model level, supporting both self-service applicants and consultant-managed student records.

> **Project status:** This README documents the repository's Django model and route structure and the workflows represented by the application. Feature availability can depend on permissions, configuration and the active branch. It is not a claim of production certification or an independent security audit.

## ✨ Features

### 1. Administrator portal

- Central recruitment dashboard and operational summaries.
- Create, edit, pause, close and manage job postings.
- Import job information from supported CSV files, PDF documents and webpage URLs.
- Review extracted job information before confirming imported records.
- Track job-import batches, imported records and skipped duplicates.
- Configure job-specific eligibility criteria, including minimum CGPA, maximum backlogs, eligible departments, degrees, graduation years and required skills.
- Manage interview slots by job category, including timing and capacity.
- Run automated interview scheduling or manage interview allocations manually.
- Review applicant details, applications and uploaded resumes.
- Update application decisions.
- Review employer verification requests and approve, reject or suspend employer accounts.
- Review consultant accounts.
- Retry failed email notifications where supported.
- Export interview schedules and selected-candidate reports as CSV.

### 2. Employer portal

- Separate employer registration and login.
- Organisation profile with company and contact information.
- Verification workflow with pending, approved, rejected and suspended states.
- Create and manage company-owned job postings.
- Save job drafts while verification is pending.
- Publish open jobs subject to employer approval.
- Review applications associated with the employer's own job postings.
- Submit shortlist, selection or rejection decisions through the employer workflow.

Employer-created job postings are linked to an `EmployerProfile`. Administrator-created or imported jobs can remain unowned.

### 3. Consultant portal

- Consultant registration and sign-in.
- Administrative approval workflow.
- Consultant dashboard.
- Manage consultant-associated college records.
- Search and select city/institution directory entries.
- Add, view, edit and manage student records.
- Import student information from supported CSV, Excel, PDF, DOCX and webpage URL sources.
- Preview parsed records and review import outcomes before confirmation.
- Maintain student-consent records, including status, scope, authorisation method, evidence reference and policy version.
- Submit eligible student records to a selected job through a tracked bulk-application batch.
- Track successful, skipped and failed bulk-application counts.

### 4. Applicant / student experience

- Account-based applicant registration and login where enabled.
- Browse available job opportunities.
- Review job information and eligibility requirements.
- Submit job applications.
- Upload supported resume formats.
- Extract resume text and structured profile information where parsing succeeds.
- Track application status.
- View interview information when an interview has been scheduled.
- Receive recruitment-related status and interview communication where enabled.

### 5. Job ingestion and extraction

| Source | Processing purpose |
|---|---|
| CSV | Parse structured job rows using the supported import format. |
| PDF | Extract readable text and identify job-related fields. |
| Webpage URL | Retrieve webpage content and extract supported job information. |

Typical workflow:

`Source submission → extraction → field validation → duplicate check → preview/review → confirmation → saved job records`

Extraction quality depends on source structure, page accessibility, PDF text availability and the consistency of supplied data. Scanned documents and changing webpage layouts may require manual correction.

### 6. Interview scheduling and notifications

- Interview slots are grouped by job category.
- Each slot has a start time, end time and capacity.
- Each application can have at most one associated interview record.
- Interviews record scheduling mode (`AUTO_BATCH` or `MANUAL`) and interview status.
- Notification records are associated with applicants and applications.
- Email records retain type, delivery status, retry count and error information.

---

## 🧰 Technology stack

| Layer | Implementation |
|---|---|
| Language | Python |
| Web framework | Django |
| Backend structure | Django URL routing, views, ORM models and service modules |
| Database in current settings | SQLite |
| Frontend | HTML5, CSS3, JavaScript and Django templates |
| Job extraction | CSV parsing, PDF text extraction and webpage parsing |
| Student import | CSV, Excel, PDF, DOCX and webpage extraction paths |
| Resume handling | PDF/DOCX upload and parsing workflow |
| Email | Django SMTP email backend, configured through environment variables |
| Data exchange | CSV import and CSV report export |

The repository settings supplied for this documentation configure SQLite. PostgreSQL should only be described as an active deployment target after a PostgreSQL configuration and deployment setup have been added and tested.

---

## 🏗️ System architecture

SmartCruit follows a **Django monolithic web-application architecture**. The browser communicates with Django URL routes and views. Views enforce authentication, role and ownership rules, coordinate application workflows and use the Django ORM to access the database. Dedicated service modules handle operations such as extraction, parsing, scheduling and email delivery.

```mermaid
flowchart TB
    subgraph Users["User roles"]
        ADMIN["Administrator"]
        EMP["Employer"]
        CON["Consultant"]
        APP["Applicant / Student"]
    end

    BROWSER["Web browser"]
    UI["Django templates<br/>HTML · CSS · JavaScript"]

    subgraph Core["Django application"]
        ROUTER["URL dispatcher"]
        ACCESS["Authentication, role and ownership checks"]
        VIEWS["Portal views<br/>Admin · Employer · Consultant · Applicant"]

        subgraph SERVICES["Service modules"]
            JOBEX["Job extraction<br/>CSV · PDF · URL"]
            STUIMP["Student import extraction"]
            RESUME["Resume validation and parsing"]
            SCHEDULE["Eligibility and interview scheduling"]
            NOTIFY["Email / notification handling"]
        end

        ORM["Django ORM"]
    end

    subgraph STORAGE["Persistence"]
        DB[("Relational database<br/>SQLite in current settings")]
        MEDIA[("Media storage<br/>Resumes and import files")]
    end

    subgraph EXT["External inputs and services"]
        SOURCES["Uploaded files and source webpages"]
        SMTP["Configured SMTP email provider"]
    end

    ADMIN --> BROWSER
    EMP --> BROWSER
    CON --> BROWSER
    APP --> BROWSER
    BROWSER <--> UI
    UI <--> ROUTER
    ROUTER --> ACCESS --> VIEWS
    VIEWS <--> SERVICES
    VIEWS <--> ORM
    SERVICES <--> ORM
    ORM <--> DB
    VIEWS <--> MEDIA
    SERVICES <--> MEDIA
    SOURCES --> JOBEX
    SOURCES --> STUIMP
    JOBEX --> ORM
    STUIMP --> ORM
    RESUME --> ORM
    SCHEDULE --> ORM
    NOTIFY --> SMTP
```

### Architecture responsibilities

1. **Presentation layer:** role-specific pages, forms, dashboards, tables and status views.
2. **Routing and access control:** URL dispatch, authentication, role checks and object-ownership checks.
3. **Application layer:** portal views coordinate employer, consultant, applicant, job, application and interview workflows.
4. **Service layer:** extraction, resume parsing, scheduling and email operations.
5. **Persistence layer:** Django models store user profiles, jobs, applicants, applications, consent, interviews and notifications.
6. **External interfaces:** uploaded documents, source webpages and the configured email provider.

This is a logical architecture diagram. It does not represent separate microservices or claim that the application is deployed across multiple servers.

---

## 🔄 Data Flow Diagrams

These DFDs describe the main logical movement of information through SmartCruit. They are process/data-flow diagrams, not infrastructure diagrams.

### DFD Level 0: Context diagram

```mermaid
flowchart LR
    ADMIN["Administrator"]
    EMP["Employer"]
    CON["Consultant"]
    APP["Applicant / Student"]
    SOURCES["External webpages<br/>and uploaded files"]
    EMAIL["Email provider"]

    SYS(("0. SmartCruit<br/>Recruitment Management System"))

    ADMIN -->|"Job data, imports, approvals, criteria, slots and decisions"| SYS
    SYS -->|"Dashboards, import results, candidate data and reports"| ADMIN

    EMP -->|"Organisation profile, job postings and application decisions"| SYS
    SYS -->|"Verification status, job and applicant information"| EMP

    CON -->|"College/student data, imports, consent and bulk-apply requests"| SYS
    SYS -->|"Import previews, student records and batch outcomes"| CON

    APP -->|"Registration, profile, resume and job application"| SYS
    SYS -->|"Job listings, application status and interview details"| APP

    SOURCES -->|"Job advertisements and student datasets"| SYS
    SYS -->|"Notification requests"| EMAIL
    EMAIL -->|"Delivery outcome"| SYS
```

### DFD Level 1: Major process decomposition

```mermaid
flowchart TB
    ADMIN["Administrator"]
    EMP["Employer"]
    CON["Consultant"]
    APP["Applicant / Student"]
    SRC["Webpages and uploaded files"]
    MAIL["Email provider"]

    P1(("1.0 Identity and<br/>role management"))
    P2(("2.0 Employer and<br/>job management"))
    P3(("3.0 Student and<br/>institution management"))
    P4(("4.0 Eligibility and<br/>application processing"))
    P5(("5.0 Interview<br/>scheduling"))
    P6(("6.0 Decisions,<br/>notifications and reports"))

    D1[("D1 User accounts and profiles")]
    D2[("D2 Employers, job categories and postings")]
    D3[("D3 Job import batches")]
    D4[("D4 Colleges, applicants and student imports")]
    D5[("D5 Student consent records")]
    D6[("D6 Applications and bulk application batches")]
    D7[("D7 Interview slots and interviews")]
    D8[("D8 Notification records")]

    ADMIN -->|"Admin login and management actions"| P1
    EMP -->|"Employer registration / login"| P1
    CON -->|"Consultant registration / login"| P1
    APP -->|"Applicant registration / login"| P1
    P1 <--> D1

    ADMIN -->|"Job import and administration"| P2
    EMP -->|"Company profile and job postings"| P2
    SRC -->|"Job source content"| P2
    P2 <--> D2
    P2 <--> D3

    CON -->|"College, student and import data"| P3
    SRC -->|"Student source content"| P3
    P3 <--> D1
    P3 <--> D4
    P3 <--> D5

    APP -->|"Application and resume"| P4
    CON -->|"Bulk application request"| P4
    D2 -->|"Job and eligibility information"| P4
    D4 -->|"Applicant/student details"| P4
    D5 -->|"Consent state and scope"| P4
    P4 <--> D6
    P4 -->|"Applications for owned jobs"| EMP

    ADMIN -->|"Slot setup and scheduling request"| P5
    D6 -->|"Applications eligible for scheduling"| P5
    P5 <--> D7

    EMP -->|"Employer application decision"| P6
    ADMIN -->|"Administrative decision / report request"| P6
    D6 --> P6
    D7 --> P6
    P6 <--> D8
    P6 -->|"Email request"| MAIL
    MAIL -->|"Delivery outcome"| P6
    P6 -->|"Recruitment status / interview communication"| APP
    P6 -->|"Reports and notification outcomes"| ADMIN
```

### DFD Level 2: Job ingestion and employer publishing

```mermaid
flowchart TB
    ADMIN["Administrator"]
    EMP["Employer"]
    SOURCE["CSV / PDF / webpage URL"]

    A(("2.1 Receive source or<br/>job form"))
    B(("2.2 Extract / parse<br/>job fields"))
    C(("2.3 Validate and<br/>normalise fields"))
    D(("2.4 Check duplicates<br/>and prepare preview"))
    E(("2.5 Review and<br/>confirm job data"))
    F(("2.6 Apply employer<br/>verification rules"))
    G(("2.7 Save / update<br/>job posting"))

    DB1[("ImportBatch")]
    DB2[("JobCategory")]
    DB3[("JobPosting")]
    DB4[("EmployerProfile")]

    ADMIN -->|"Import source / manual job details"| A
    EMP -->|"Company job details"| A
    SOURCE --> A
    A -->|"Import metadata"| DB1
    A --> B --> C --> D
    DB3 -->|"Existing jobs for duplicate check"| D
    D -->|"Preview and validation result"| ADMIN
    ADMIN -->|"Confirm / edit / discard"| E
    E -->|"Category lookup"| DB2
    E --> F
    EMP -->|"Employer-owned job request"| F
    DB4 -->|"Verification status"| F
    F -->|"Approved publishing state / draft state"| G
    G --> DB3
    DB1 -->|"Import counts and status"| ADMIN
    DB3 -->|"Job catalogue"| EMP
```

### DFD Level 2: Consultant student management and consent

```mermaid
flowchart TB
    CON["Consultant"]
    ADMIN["Administrator"]
    SOURCE["CSV / Excel / PDF / DOCX / URL"]

    A(("3.1 Register consultant"))
    B(("3.2 Review consultant<br/>approval status"))
    C(("3.3 Open consultant<br/>workspace"))
    D(("3.4 Enter or import<br/>student records"))
    E(("3.5 Extract, validate<br/>and preview data"))
    F(("3.6 Confirm and save<br/>student records"))
    G(("3.7 Associate student<br/>with college"))
    H(("3.8 Record or update<br/>student consent"))

    U[("User and ConsultantProfile")]
    CITIES[("City and InstitutionDirectory")]
    COLLEGE[("College")]
    STUDENT[("Applicant")]
    BATCH[("StudentImportBatch")]
    CONSENT[("StudentConsent")]

    CON --> A --> U
    ADMIN -->|"Approve / reject / suspend"| U
    CON --> B
    U --> B
    B -->|"Approved"| C
    B -->|"Pending / rejected"| CON
    C --> D
    SOURCE --> D
    D --> E
    E -->|"Preview / validation feedback"| CON
    CON -->|"Confirm records"| F
    F --> STUDENT
    F --> BATCH
    CITIES --> G
    CON -->|"College association"| G
    G <--> COLLEGE
    COLLEGE -->|"College reference"| STUDENT
    CON -->|"Consent status, scope and evidence"| H
    STUDENT -->|"Applicant reference"| H
    U -->|"Consultant reference"| H
    H <--> CONSENT
    STUDENT -->|"Managed student records"| CON
    BATCH -->|"Import outcome"| CON
```

### DFD Level 2: Application, eligibility and interview workflow

```mermaid
flowchart TB
    APP["Applicant / Student"]
    CON["Consultant"]
    EMP["Employer"]
    ADMIN["Administrator"]
    EMAIL["Email provider"]

    A(("4.1 Receive individual<br/>or bulk application"))
    B(("4.2 Check job status,<br/>eligibility and consent"))
    C(("4.3 Create application<br/>and batch outcome"))
    D(("4.4 Review application<br/>and update decision"))
    E(("5.1 Configure interview<br/>slots"))
    F(("5.2 Allocate eligible<br/>applications"))
    G(("6.1 Create notification<br/>record"))
    H(("6.2 Send email and<br/>record delivery result"))

    JOB[("JobPosting and<br/>JobEligibilityCriteria")]
    STUDENT[("Applicant and<br/>StudentConsent")]
    APPLICATION[("Application and<br/>BulkApplicationBatch")]
    INTERVIEW[("InterviewSlot and Interview")]
    NOTIFICATION[("Notification")]

    APP -->|"Application and resume"| A
    CON -->|"Bulk application request"| A
    A --> B
    JOB -->|"Job status and criteria"| B
    STUDENT -->|"Student details and consent"| B
    B -->|"Validation result"| C
    C <--> APPLICATION
    C -->|"Application information"| EMP

    EMP -->|"Employer decision"| D
    ADMIN -->|"Administrative decision"| D
    APPLICATION --> D
    D -->|"Updated application status"| APPLICATION

    ADMIN -->|"Slot date, category and capacity"| E
    E <--> INTERVIEW
    APPLICATION -->|"Eligible applications"| F
    INTERVIEW -->|"Available slots"| F
    F -->|"Interview allocation"| INTERVIEW

    D -->|"Selection / rejection event"| G
    F -->|"Interview scheduled event"| G
    G <--> NOTIFICATION
    G --> H
    H -->|"Email request"| EMAIL
    EMAIL -->|"Delivery result"| H
    H -->|"Update delivery status"| NOTIFICATION
    H -->|"Recruitment communication"| APP
```

---

## 🗃️ Entity Relationship Diagram

The ERD follows the model classes and foreign-key relationships in `recruitment/models.py`. Django's built-in `User` model is represented as `USER`. `PK` means primary key and `FK` means foreign key.

```mermaid
erDiagram
    USER ||--o| EMPLOYER_PROFILE : "has"
    USER ||--o| CONSULTANT_PROFILE : "has"
    USER o|--o| APPLICANT : "optional account"
    USER ||--o{ IMPORT_BATCH : "creates"

    EMPLOYER_PROFILE o|--o{ JOB_POSTING : "owns"
    JOB_CATEGORY ||--o{ JOB_POSTING : "classifies"
    IMPORT_BATCH o|--o{ JOB_POSTING : "imports"
    JOB_POSTING ||--o| JOB_ELIGIBILITY_CRITERIA : "defines"

    CONSULTANT_PROFILE ||--o{ COLLEGE : "manages"
    CITY o|--o{ COLLEGE : "locates"
    CITY ||--o{ INSTITUTION_DIRECTORY : "contains"
    INSTITUTION_DIRECTORY o|--o{ COLLEGE : "matches"
    COLLEGE o|--o{ APPLICANT : "associates"

    CONSULTANT_PROFILE ||--o{ STUDENT_IMPORT_BATCH : "creates"
    COLLEGE ||--o{ STUDENT_IMPORT_BATCH : "receives"

    APPLICANT ||--o{ STUDENT_CONSENT : "has"
    CONSULTANT_PROFILE ||--o{ STUDENT_CONSENT : "records"

    CONSULTANT_PROFILE ||--o{ BULK_APPLICATION_BATCH : "submits"
    JOB_POSTING ||--o{ BULK_APPLICATION_BATCH : "targets"
    APPLICANT ||--o{ APPLICATION : "submits"
    JOB_POSTING ||--o{ APPLICATION : "receives"
    CONSULTANT_PROFILE o|--o{ APPLICATION : "submits for"
    BULK_APPLICATION_BATCH o|--o{ APPLICATION : "groups"

    JOB_CATEGORY ||--o{ INTERVIEW_SLOT : "groups"
    APPLICATION ||--o| INTERVIEW : "may have"
    INTERVIEW_SLOT ||--o{ INTERVIEW : "hosts"

    APPLICANT ||--o{ NOTIFICATION : "receives"
    APPLICATION ||--o{ NOTIFICATION : "generates"

    USER {
        int id PK
        string username
        string email
        string password
    }

    EMPLOYER_PROFILE {
        int id PK
        int user_id FK
        string company_name
        string company_website
        string industry
        string company_size
        string contact_name
        string contact_phone
        string designation
        string company_description
        string verification_status
        datetime created_at
        datetime updated_at
    }

    CONSULTANT_PROFILE {
        int id PK
        int user_id FK
        string organization_name
        string contact_phone
        string status
        datetime created_at
    }

    JOB_CATEGORY {
        int category_id PK
        string category_name
        string description
    }

    IMPORT_BATCH {
        int batch_id PK
        int admin_id FK
        string source_name
        string source_file
        string source_url
        string file_type
        int records_imported
        int duplicates_skipped
        string import_status
        datetime uploaded_at
    }

    JOB_POSTING {
        int job_id PK
        int category_id FK
        int batch_id FK
        int employer_id FK
        string company_name
        string job_title
        text description
        text qualifications
        date application_deadline
        string status
        datetime created_at
    }

    JOB_ELIGIBILITY_CRITERIA {
        int id PK
        int job_id FK
        decimal minimum_cgpa
        int maximum_backlogs
        json eligible_departments
        json eligible_degrees
        json eligible_graduation_years
        json required_skills
        datetime updated_at
    }

    CITY {
        int id PK
        string city_name
        string state_name
    }

    INSTITUTION_DIRECTORY {
        int id PK
        int city_id FK
        string college_name
    }

    COLLEGE {
        int id PK
        int consultant_id FK
        int city_id FK
        int directory_entry_id FK
        string college_name
        string location
        string external_place_id
        datetime created_at
    }

    APPLICANT {
        int applicant_id PK
        int user_id FK
        int college_id FK
        string name
        string email
        string phone
        string qualification
        string degree
        string resume_path
        string resume_mime_type
        int resume_size_kb
        json profile_data
        text parsed_resume_text
        json parsed_resume_data
        string resume_parse_status
        string student_id
        string department
        int graduation_year
        decimal cgpa
        int backlogs
        json skills
    }

    STUDENT_IMPORT_BATCH {
        int id PK
        int consultant_id FK
        int college_id FK
        string source_name
        string source_file
        string source_url
        string file_type
        int records_imported
        int duplicates_skipped
        int failed_records
        string import_status
        datetime uploaded_at
    }

    STUDENT_CONSENT {
        int id PK
        int applicant_id FK
        int consultant_id FK
        string status
        string authorization_method
        string evidence_reference
        text consent_scope
        string policy_version
        datetime granted_at
        datetime revoked_at
        datetime created_at
    }

    BULK_APPLICATION_BATCH {
        int id PK
        int consultant_id FK
        int job_id FK
        int total_students
        int successful
        int skipped
        int failed
        string status
        datetime created_at
        datetime completed_at
    }

    APPLICATION {
        int application_id PK
        int applicant_id FK
        int job_id FK
        int submitted_by_consultant_id FK
        int bulk_batch_id FK
        datetime applied_at
        string application_status
        datetime status_updated_at
        string submission_source
    }

    INTERVIEW_SLOT {
        int slot_id PK
        int category_id FK
        datetime start_time
        datetime end_time
        int capacity
        int booked_count
    }

    INTERVIEW {
        int interview_id PK
        int application_id FK
        int slot_id FK
        string interview_status
        string scheduling_mode
        datetime scheduled_at
    }

    NOTIFICATION {
        int notification_id PK
        int applicant_id FK
        int application_id FK
        string email_type
        string email_subject
        string email_status
        int retry_count
        text error_message
        datetime sent_at
    }
```

### Main entity responsibilities

| Entity | Responsibility |
|---|---|
| `User` | Django authentication identity and account credentials. |
| `EmployerProfile` | Employer organisation, contact details and verification state. |
| `ConsultantProfile` | Consultant organisation details and approval state. |
| `JobCategory` | Job grouping and category-aware interview scheduling. |
| `ImportBatch` | Administrator job-import source and processing outcome. |
| `JobPosting` | Job details, category, optional employer owner and optional import batch. |
| `JobEligibilityCriteria` | Job-specific academic and skill requirements. |
| `City` / `InstitutionDirectory` | City and institution reference data. |
| `College` | Consultant-managed college record and directory association. |
| `Applicant` | Central candidate/student profile and resume information. |
| `StudentImportBatch` | Consultant student-import source and processing outcome. |
| `StudentConsent` | Consultant/student consent status, scope and evidence metadata. |
| `BulkApplicationBatch` | Consultant-led applications to a job and aggregate processing counts. |
| `Application` | Applicant-to-job application, status and submission source. |
| `InterviewSlot` / `Interview` | Interview timing, capacity and application allocation. |
| `Notification` | Recruitment email type, delivery state and retry information. |

### Relationship and constraint notes

- `EmployerProfile.user` and `ConsultantProfile.user` are one-to-one relationships with Django `User`.
- `Applicant.user` is optional and one-to-one. Consultant-managed student records do not require a login account.
- `JobPosting.employer` is optional, allowing administrator-created/imported jobs without an employer owner.
- `JobPosting.batch` is optional, allowing manually created jobs as well as imported jobs.
- `JobEligibilityCriteria.job` is one-to-one with `JobPosting`.
- `StudentConsent` is unique for each applicant-consultant pair.
- `Application` is unique for each applicant-job pair.
- `Interview.application` is one-to-one, so an application can have at most one interview record.
- `College.city`, `College.directory_entry`, `Applicant.college`, `Application.submitted_by_consultant` and `Application.bulk_batch` are optional relationships.
- `JobPosting.category`, `College.consultant`, `StudentImportBatch.consultant` and `StudentImportBatch.college` are required relationships.

The ERD documents model-level relationships. Django model definitions and generated migrations remain authoritative if the schema changes.

---

## 📁 Project structure

```text
SmartCruit/
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── recruitment/
│   ├── migrations/
│   ├── services/
│   │   ├── extractor.py
│   │   ├── student_import_extractor.py
│   │   ├── resume_parser.py
│   │   ├── scheduler.py
│   │   └── email_service.py
│   ├── templates/
│   ├── static/
│   ├── models.py
│   ├── views.py
│   └── urls.py
├── assets/
│   └── smartcruit-logo.svg
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

This is a high-level tree. Template and service subdirectories can change as the application evolves.

---

## 🚀 Installation and setup

### Prerequisites

- Python 3.x compatible with `requirements.txt`
- pip
- Git
- A terminal or command prompt

### 1. Clone the repository

```bash
git clone https://github.com/Soham-Rana/SmartCruit.git
cd SmartCruit
```

### 2. Create and activate a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Windows Command Prompt**

```bat
python -m venv .venv
.\.venv\Scripts\activate.bat
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root. The current settings read the following values:

```env
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=
```

Do not commit real secrets, populated `.env` files, production credentials or private candidate documents.

### 5. Apply database migrations

```bash
python manage.py migrate
```

### 6. Create an administrator account

```bash
python manage.py createsuperuser
```

### 7. Start the development server

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser.

---

## 🧪 Testing and maintenance

Run Django's system checks:

```bash
python manage.py check
```

Run the automated test suite:

```bash
python manage.py test
```

Create and apply migrations after model changes:

```bash
python manage.py makemigrations
python manage.py migrate
```

Before a release, test role permissions, employer ownership checks, consultant-to-student access, consent enforcement, file uploads, import limits, application uniqueness, interview capacity and notification failure handling.

---

## 🔐 Security and responsible use

SmartCruit handles personal information, academic details, resumes and recruitment decisions. These records should be treated as sensitive.

- Keep `SECRET_KEY`, email credentials and other secrets outside source control.
- Use HTTPS in deployment and configure secure session and CSRF cookies.
- Set `DEBUG=False` and configure `ALLOWED_HOSTS` correctly in production.
- Keep Django and third-party dependencies patched.
- Enforce authentication, role permissions and object-ownership checks on the server.
- Validate uploaded file type, content and size; do not trust filenames or browser-provided MIME types alone.
- Protect URL-based extraction against SSRF, including redirects and private/loopback destinations.
- Apply resource limits to uploaded and parsed documents.
- Neutralise spreadsheet formula content in CSV exports.
- Rate-limit authentication and other abuse-sensitive endpoints.
- Store resumes and import files in access-controlled storage.
- Enforce consent scope before consultant-led applications.
- Avoid logging passwords, tokens, full resumes or unnecessary personal information.
- Review the official Django deployment checklist before exposing the application publicly.

Security work is ongoing. The presence of a security-related feature does not prove that every attack path has been eliminated.

---

## 🛣️ Potential future improvements

These are possible extensions, not claims about existing functionality:

- Production deployment configuration and PostgreSQL migration/validation.
- Stronger audit history for consent changes and recruitment decisions.
- Background task processing for large imports, resume parsing and email delivery.
- More comprehensive automated tests, including permission, upload, SSRF and scheduling edge cases.
- Monitoring, structured logging and operational alerting.
- Employer analytics and richer candidate pipeline reporting.
- Improved extraction quality and support for additional document layouts.
- Accessibility and usability testing across devices.

---

## 🤝 Contributing

1. Fork the repository.
2. Create a focused feature branch.
3. Make and test your changes.
4. Keep documentation and diagrams synchronised with code changes.
5. Submit a pull request describing the change and its verification.

For substantial changes, open an issue first to discuss the proposed direction.

---

## 📄 License

See the [`LICENSE`](LICENSE) file for the applicable license and usage terms.

---

<div align="center">

**SmartCruit**

*Making recruitment workflows more organised, transparent and manageable.*

[Back to top](#smartcruit)

</div>
