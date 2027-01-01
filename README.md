<div align="center">
  <img src="assets/smartcruit-logo.svg"
       alt="SmartCruit Logo"
       width="360" />
</div>

<div align="center">

### A smarter, structured approach to recruitment management

**Automated job ingestion · Candidate management · College/consultant coordination · Fair interview scheduling**

[![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-Backend-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Database](https://img.shields.io/badge/Database-SQLite%20%7C%20PostgreSQL%20ready-003B57?logo=postgresql&logoColor=white)](https://www.sqlite.org/)
[![License](https://img.shields.io/badge/License-See%20LICENSE-blue)](LICENSE)

[Overview](#-overview) · [Features](#-features) · [Architecture](#-system-architecture) · [DFDs](#-data-flow-diagrams) · [ERD](#-entity-relationship-diagram) · [Installation](#-installation-and-setup)

</div>

---

## Employer Portal (new)

SmartCruit now includes an employer workspace with separate company registration and login, organisation verification, an employer dashboard, company-owned job postings, applicant review, and shortlist/reject actions. New employer-created jobs are linked to the employer profile. Existing admin-imported and manually created jobs remain unowned and continue to work as before.

Company accounts begin in **Pending Verification**. Administrators can review and approve, reject, suspend, or return an employer account to pending status from **Admin Portal → Employers**. Pending employers can save job drafts; only approved employers can publish open jobs.

Employer routes:
- `/employer/register/` and `/employer/login/`
- `/employer/dashboard/`
- `/employer/jobs/` and `/employer/jobs/create/`
- `/employer/applications/`


## 📌 Overview

**SmartCruit** is a Django-based recruitment management platform designed to bring job discovery, candidate intake, eligibility checking, interview coordination and recruitment communication into one organized workflow.

The platform supports multiple operational roles:

- **Administrator:** manages recruitment operations, job data, imports, eligibility rules, interview slots, candidate decisions and system oversight.
- **Consultant:** works with an approved account to manage student/candidate records associated with their institution or assigned workflow, including manual entry and bulk import.
- **Applicant / Student:** explores available opportunities, submits applications and resumes where the workflow permits, and tracks recruitment progress and interview information.

SmartCruit aims to reduce repetitive administrative work, improve visibility across recruitment stages and apply consistent scheduling rules.

> **Project status:** Features described below reflect the current documented project scope. Availability can depend on configuration, permissions and the active code branch. This README does not claim that the system is a production-hardened or externally audited recruitment service.

## ✨ Features

### 1. Administrator portal

- **Centralized dashboard:** recruitment overview, candidate/application information and operational summaries.
- **Job management:** manage job advertisements and their associated categories and eligibility requirements.
- **Multi-format job ingestion:** import job information from supported CSV files, PDF documents and webpage URLs.
- **Review before publishing:** inspect and correct extracted job information before adding it to the active job catalogue.
- **Import tracking:** retain import-batch information and processing outcomes.
- **Duplicate handling:** identify likely duplicate job records during ingestion using configured matching fields.
- **Eligibility configuration:** define job-specific eligibility requirements used during candidate/application workflows.
- **Interview-slot management:** create and manage slots with category/job-type restrictions and capacity limits.
- **Automated scheduling:** allocate eligible applicants to available slots while enforcing configured scheduling constraints.
- **Candidate review:** inspect applicant details, application status and submitted resume files.
- **Recruitment decisions:** record selection/rejection outcomes through the administrative workflow.
- **Email/notification oversight:** inspect notification outcomes and retry failed deliveries where supported.
- **Operational reporting:** export supported recruitment and interview data to CSV.

### 2. Consultant portal

- **Consultant registration and sign-in:** consultants can create an account and access the consultant workflow.
- **Administrative approval:** consultant access is subject to the configured approval process.
- **Consultant dashboard:** access the consultant-facing student/candidate management area.
- **Student record management:** add and maintain student records through the available manual-entry workflow.
- **Bulk student import:** import student information from CSV, Excel, PDF, DOCX and webpage URL sources where supported; review parsed records and import outcomes.
- **Institution directory:** maintain city/state and institution directory data, associate consultant-managed colleges with directory entries, and link student records to colleges.
- **Student consent records:** record consultant/student consent state, scope, authorization method and related evidence metadata.
- **Bulk applications:** submit eligible student applications to a selected job through a tracked consultant batch, with successful, skipped and failed counts.
- **Record maintenance:** review and update imported or manually created student details.
- **Application coordination:** support the recruitment workflow for eligible student records without requiring every imported record to become a separate login account.

### 3. Applicant / student experience

- **Account-based applicant workflow:** applicants can register and sign in where account-based access is enabled.
- **Job discovery:** view available job opportunities and relevant job information.
- **Eligibility-aware recruitment:** job-specific criteria include minimum CGPA, maximum backlogs, eligible departments/degrees/graduation years and required skills.
- **Resume parsing:** extract resume text and structured profile information, with a parse status for tracking processing.
- **Application submission:** submit an application and the required candidate information/resume through the supported workflow.
- **Application tracking:** view the progress/status of submitted applications.
- **Interview visibility:** view scheduled interview information when an interview has been allocated.
- **Recruitment notifications:** access relevant status and interview communication where enabled.

### 4. Job ingestion and extraction

SmartCruit is designed to reduce manual re-entry of job advertisements.

| Source | Intended workflow |
|---|---|
| CSV | Parse structured job rows using the expected import format. |
| PDF | Extract readable text and identify job-related fields. |
| Webpage URL | Retrieve webpage content and extract supported job information. |

**Import workflow:** source submission → extraction/parsing → validation → duplicate checks → human review/editing → save/publish → import outcome.

Extraction is not guaranteed to work with every website or PDF layout. Website access restrictions, changing page structures, scanned PDFs and inconsistent source data can affect results.

### 5. Interview scheduling

- Category/job-type-aware slot organization.
- Configurable slot capacity.
- Allocation of eligible candidates to available slots.
- Protection against duplicate or conflicting allocations according to the configured rules.
- Interview status visibility for the relevant recruitment workflow.

Scheduling rules should be treated as application-level business constraints. The exact behavior depends on the active scheduler implementation and database constraints.

### 6. Notifications and communication

- Recruitment-related email notifications.
- Delivery status tracking where notification logs are enabled.
- Failure visibility and retry support where implemented.
- Applicant-facing access to relevant communication/status information.

### 7. User interface

- Responsive web interface.
- Light/dark theme support.
- Dashboard-oriented navigation.
- Interactive tables, filters and status indicators.
- UI transitions and visual feedback.

---

## 🧰 Technology stack

| Layer | Technologies |
|---|---|
| Language | Python |
| Web framework | Django |
| Backend architecture | Django views, models, forms and service modules |
| Database | SQLite for local development; PostgreSQL-compatible design/configuration where supported |
| Frontend | HTML5, CSS3, JavaScript |
| Data extraction | CSV parsing, PDF text extraction and webpage parsing |
| Resume handling | Supported document upload and parsing workflow |
| Notifications | Configured email service / local development fallback |
| Data exchange | CSV import and export |

Refer to [`requirements.txt`](requirements.txt) for the dependency versions used by the repository. The actual deployed database and email provider depend on environment configuration.

---

## 🏗️ System architecture

SmartCruit follows a conventional Django web-application structure:

1. **Presentation layer:** role-specific pages, forms, dashboards and tables.
2. **Application layer:** Django views and workflow orchestration.
3. **Service layer:** focused operations such as extraction, scheduling, resume processing and email delivery.
4. **Data layer:** Django ORM models and the configured relational database.
5. **External interfaces:** uploaded documents, source webpages and configured email delivery services.

```mermaid
flowchart TB
    A[Administrator] --> UI[SmartCruit Web Interface]
    C[Consultant] --> UI
    S[Applicant / Student] --> UI

    UI --> AUTH[Authentication and Role Checks]
    AUTH --> APP[Django Application Layer]

    APP --> JOB[Job and Eligibility Management]
    APP --> IMP[Import and Extraction Services]
    APP --> STU[Student and Applicant Management]
    APP --> SCH[Interview Scheduling Service]
    APP --> NOT[Notification Service]
    APP --> REP[Reports and Exports]

    IMP --> SRC[(CSV / PDF / Web Sources)]
    JOB --> DB[(Relational Database)]
    IMP --> DB
    STU --> DB
    SCH --> DB
    NOT --> DB
    REP --> DB

    STU --> FILES[(Resume and Document Storage)]
    NOT --> MAIL[Configured Email Provider]
```

---

## 🔄 Data Flow Diagrams

The following DFDs describe the logical system workflows. They are maintained in Mermaid so they remain readable, editable and version-controllable directly in GitHub.

### DFD Level 0 — Context diagram

The entire SmartCruit application is represented as one process interacting with its external entities.

```mermaid
flowchart LR
    ADMIN[Administrator]
    CONSULT[Consultant]
    APPLICANT[Applicant / Student]
    SOURCES[Job Sources: CSV, PDF, Web]
    EMAIL[Email Service]

    SYSTEM((0. SmartCruit Recruitment Management System))

    ADMIN -->|Job data, eligibility rules, slot setup, decisions| SYSTEM
    SYSTEM -->|Dashboards, import results, reports, candidate data| ADMIN

    CONSULT -->|Registration, student data, bulk imports| SYSTEM
    SYSTEM -->|Approval status, student records, workflow information| CONSULT

    APPLICANT -->|Registration, profile, application, resume| SYSTEM
    SYSTEM -->|Jobs, eligibility-related information, status, interview details| APPLICANT

    SOURCES -->|Job advertisements and source content| SYSTEM
    SYSTEM -->|Parsed and validated import results| ADMIN

    SYSTEM -->|Notification requests| EMAIL
    EMAIL -->|Delivery outcome| SYSTEM
```

### DFD Level 1 — Major process decomposition

```mermaid
flowchart TB
    ADMIN[Administrator]
    CONSULT[Consultant]
    APPLICANT[Applicant / Student]
    SOURCE[CSV / PDF / Web Sources]
    EMAIL[Email Service]

    P1((1.0 Authentication and Access Control))
    P2((2.0 Job Import and Management))
    P3((3.0 Consultant and Student Management))
    P4((4.0 Eligibility and Application Processing))
    P5((5.0 Interview Scheduling))
    P6((6.0 Decisions and Notifications))
    P7((7.0 Reporting))

    D1[(D1 Users and Role Profiles)]
    D2[(D2 Jobs and Categories)]
    D3[(D3 Import Batches)]
    D4[(D4 Colleges and Student Records)]
    D5[(D5 Applications and Eligibility)]
    D6[(D6 Interview Slots and Interviews)]
    D7[(D7 Notifications)]

    ADMIN --> P1
    CONSULT --> P1
    APPLICANT --> P1
    P1 <--> D1

    ADMIN --> P2
    SOURCE --> P2
    P2 --> D2
    P2 --> D3
    P2 --> ADMIN

    CONSULT --> P3
    P3 <--> D1
    P3 <--> D4

    APPLICANT --> P4
    P4 <--> D2
    P4 <--> D4
    P4 <--> D5

    ADMIN --> P5
    P5 <--> D5
    P5 <--> D6

    ADMIN --> P6
    P6 <--> D5
    P6 <--> D7
    P6 --> EMAIL
    EMAIL --> P6
    P6 --> APPLICANT

    ADMIN --> P7
    P7 --> D2
    P7 --> D3
    P7 --> D4
    P7 --> D5
    P7 --> D6
    P7 --> ADMIN
```

### DFD Level 2 — Job import and validation

```mermaid
flowchart TD
    ADMIN[Administrator]
    SOURCE[CSV / PDF / Webpage URL]

    A((2.1 Receive Import Source))
    B((2.2 Extract Source Content))
    C((2.3 Parse Job Fields))
    D((2.4 Validate Required Fields))
    E((2.5 Check Duplicate Records))
    F((2.6 Present Staging Preview))
    G((2.7 Approve and Save Jobs))
    H((2.8 Record Import Outcome))

    JOBS[(Job Records)]
    BATCH[(Import Batch Records)]

    ADMIN -->|Select source and submit| A
    SOURCE --> A
    A --> B
    B --> C
    C --> D
    D -->|Invalid data / validation errors| F
    D -->|Valid records| E
    JOBS --> E
    E -->|New records| F
    E -->|Duplicates / skipped records| H
    F -->|Review and edit| ADMIN
    ADMIN -->|Confirm approved records| G
    G --> JOBS
    G --> H
    H --> BATCH
    H -->|Import summary| ADMIN
```

### DFD Level 2 — Consultant student management

```mermaid
flowchart TD
    CONSULT[Consultant]
    ADMIN[Administrator]

    A((3.1 Consultant Registration))
    B((3.2 Verify Approval Status))
    C((3.3 Open Consultant Workspace))
    D((3.4 Enter Student Manually))
    E((3.5 Upload Student Dataset))
    F((3.6 Parse and Validate Student Data))
    G((3.7 Review and Correct Records))
    H((3.8 Save Student Records))

    USERS[(Users and Consultant Profiles)]
    COLLEGES[(College Records)]
    STUDENTS[(Student / Applicant Records)]
    IMPORTS[(Student Import Batches)]

    CONSULT --> A
    A --> USERS
    ADMIN -->|Approve / reject / manage| USERS
    CONSULT --> B
    USERS --> B
    B -->|Approved| C
    B -->|Pending / rejected| CONSULT
    C --> D
    C --> E
    D --> G
    E --> F
    F --> G
    COLLEGES --> G
    G -->|Corrected records| H
    H --> STUDENTS
    H --> IMPORTS
    H --> CONSULT
```

### DFD Level 2 — Application and interview workflow

```mermaid
flowchart TD
    CANDIDATE[Applicant / Student]
    ADMIN[Administrator]

    A((4.1 View Available Jobs))
    B((4.2 Check Job Eligibility))
    C((4.3 Submit Application))
    D((4.4 Validate Application and Resume))
    E((4.5 Store Application))
    F((5.1 Find Eligible Candidates))
    G((5.2 Check Category and Slot Capacity))
    H((5.3 Allocate Interview Slot))
    I((6.1 Record Final Decision))
    J((6.2 Generate Notification))

    JOBS[(Jobs and Eligibility Criteria)]
    APPS[(Applications)]
    SLOTS[(Interview Slots and Interviews)]
    NOTIFY[(Notification Records)]
    EMAIL[Email Service]

    CANDIDATE --> A
    A --> JOBS
    A --> B
    B --> JOBS
    B -->|Eligible workflow| C
    C --> D
    D -->|Valid| E
    E --> APPS
    D -->|Invalid| CANDIDATE

    ADMIN --> F
    APPS --> F
    F --> G
    SLOTS --> G
    G --> H
    H --> SLOTS
    H --> APPS
    ADMIN --> I
    APPS --> I
    I --> APPS
    I --> J
    J --> NOTIFY
    J --> EMAIL
    EMAIL -->|Delivery result| NOTIFY
    NOTIFY --> CANDIDATE
```

---

## 🗃️ Entity Relationship Diagram

The ERD below follows the model classes and foreign-key relationships currently present in `recruitment/models.py`, including the consultant/student, consent and bulk-application workflows. Django's built-in `User` model is represented as `USER`. Re-check it whenever models or migrations change.

```mermaid
erDiagram
    USER {
        int id PK
        string username
        string email
        string password
    }

    CONSULTANT_PROFILE {
        int id PK
        int user_id FK
        string organization_name
        string contact_phone
        string status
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
    }

    APPLICANT {
        int applicant_id PK
        int user_id FK
        int college_id FK
        string name
        string email UK
        string qualification
        string degree
        int graduation_year
        decimal cgpa
        int backlogs
        json skills
        json profile_data
        string resume_path
        string resume_parse_status
    }

    JOBCATEGORY {
        int category_id PK
        string category_name UK
        string description
    }

    IMPORT_BATCH {
        int batch_id PK
        int admin_id FK
        string source_name
        string source_url
        string file_type
        int records_imported
        int duplicates_skipped
        string import_status
    }

    JOB_POSTING {
        int job_id PK
        int category_id FK
        int batch_id FK
        string company_name
        string job_title
        string description
        string qualifications
        date application_deadline
        string status
    }

    STUDENT_IMPORT_BATCH {
        int id PK
        int consultant_id FK
        int college_id FK
        string source_name
        string file_type
        int records_imported
        int duplicates_skipped
        int failed_records
        string import_status
    }

    STUDENT_CONSENT {
        int id PK
        int applicant_id FK
        int consultant_id FK
        string status
        string authorization_method
        string evidence_reference
        string consent_scope
        string policy_version
        datetime granted_at
        datetime revoked_at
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
    }

    APPLICATION {
        int application_id PK
        int applicant_id FK
        int job_id FK
        int submitted_by_consultant_id FK
        int bulk_batch_id FK
        datetime applied_at
        string application_status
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
        string error_message
        datetime sent_at
    }

    USER ||--o| CONSULTANT_PROFILE : owns
    USER o|--o| APPLICANT : account_for
    USER ||--o{ IMPORT_BATCH : creates

    CONSULTANT_PROFILE ||--o{ COLLEGE : manages
    CITY ||--o{ INSTITUTION_DIRECTORY : contains
    CITY o|--o{ COLLEGE : locates
    INSTITUTION_DIRECTORY o|--o{ COLLEGE : matches
    COLLEGE o|--o{ APPLICANT : associated_with

    CONSULTANT_PROFILE ||--o{ STUDENT_IMPORT_BATCH : creates
    COLLEGE ||--o{ STUDENT_IMPORT_BATCH : receives

    CONSULTANT_PROFILE ||--o{ STUDENT_CONSENT : manages
    APPLICANT ||--o{ STUDENT_CONSENT : grants

    IMPORT_BATCH o|--o{ JOB_POSTING : imports
    JOBCATEGORY ||--o{ JOB_POSTING : classifies
    JOB_POSTING ||--o| JOB_ELIGIBILITY_CRITERIA : defines

    CONSULTANT_PROFILE ||--o{ BULK_APPLICATION_BATCH : submits
    JOB_POSTING ||--o{ BULK_APPLICATION_BATCH : receives

    APPLICANT ||--o{ APPLICATION : submits
    JOB_POSTING ||--o{ APPLICATION : receives
    CONSULTANT_PROFILE o|--o{ APPLICATION : submits_for
    BULK_APPLICATION_BATCH o|--o{ APPLICATION : groups

    JOBCATEGORY ||--o{ INTERVIEW_SLOT : restricts
    APPLICATION ||--o| INTERVIEW : may_have
    INTERVIEW_SLOT ||--o{ INTERVIEW : hosts

    APPLICANT ||--o{ NOTIFICATION : receives
    APPLICATION ||--o{ NOTIFICATION : triggers

```

### Main entity responsibilities

| Entity | Responsibility |
|---|---|
| User | Authentication identity and account credentials. |
| ConsultantProfile | Consultant-specific information and approval state. |
| College | Institution master data and associations. |
| Applicant | Candidate/student profile used by recruitment workflows. |
| JobCategory | Groups jobs and supports category-aware scheduling. |
| Job | Stores recruitment opportunity details. |
| ImportBatch | Tracks administrator job-import operations. |
| StudentImportBatch | Tracks consultant student-import operations. |
| JobEligibilityCriteria | Stores job-specific eligibility requirements. |
| StudentConsent | Records a consultant's consent relationship with a student, including status, scope and evidence metadata. |
| City / InstitutionDirectory | Maintains city/state and institution reference data. |
| BulkApplicationBatch | Tracks consultant-led bulk applications to a job, including successful, skipped and failed totals. |
| InterviewSlot | Defines interview timing, category and capacity. |
| Interview | Connects a candidate/application workflow to an interview slot. |
| Notification | Tracks recruitment communication and delivery status. |

**Schema note:** This diagram documents model-level relationships, not every field or database index. `Applicant.user`, `Applicant.college`, `JobPosting.batch`, `College.city`, `College.directory_entry`, `Application.submitted_by_consultant` and `Application.bulk_batch` are nullable/optional in the current model. `Application` is unique by `(applicant, job)`; `Interview.application` is one-to-one; `JobEligibilityCriteria.job` is one-to-one; and student consent is unique by `(applicant, consultant)`. Django's generated migrations remain authoritative.

---

## 📁 Project structure

The repository is organized around a Django project and its recruitment application. The exact files can evolve; use the repository tree as the source of truth.

```text
SmartCruit/
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── data/
├── recruitment/
│   ├── migrations/
│   ├── services/
│   │   ├── extractor.py
│   │   ├── scheduler.py
│   │   └── email_service.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── templates/
│   └── static/
├── resume_parser_tests/
├── resumes/
├── DFD&ERD.html
├── server_guide.html
├── manage.py
├── requirements.txt
└── README.md
```

Some service filenames and folders above describe the documented architecture; check the current branch if a module has been renamed or reorganized.

---

## 🚀 Installation and setup

### Prerequisites

- Python 3.x
- pip
- Git
- A terminal or command prompt

### 1. Clone the repository

```bash
git clone https://github.com/Soham-Rana/SmartCruit.git
cd SmartCruit
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**

```bat
python -m venv .venv
.venv\Scripts\activate
```

**Linux / macOS:**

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

If the project uses an external email provider or other credentials, configure them through environment variables or the project's supported local configuration method.

Do not commit API keys, passwords, production credentials, private resumes or populated environment files to Git.

### 5. Apply database migrations

```bash
python manage.py migrate
```

### 6. Create an administrator account

```bash
python manage.py createsuperuser
```

Use the application's configured administrator interface for recruitment operations. Django's built-in admin site may also be available for maintenance, depending on project configuration.

### 7. Start the development server

```bash
python manage.py runserver
```

Open:

```text
http://127.0.0.1:8000/
```

> If setup fails, check the installed Python version, dependency compatibility, environment variables and migration state. For project-specific server instructions, see [`server_guide.html`](server_guide.html).

---

## 🧪 Testing

Run the Django system checks:

```bash
python manage.py check
```

Run the project's test suite:

```bash
python manage.py test
```

If standalone resume-parser tests are part of the current branch, run:

```bash
python test_resume_parser.py
```

Use test files and fixtures that do not contain real candidate personal information.

---

## 🔐 Security and responsible use

Recruitment systems handle personal information. A deployment should therefore:

- Keep `SECRET_KEY`, email credentials and API tokens outside source control.
- Use HTTPS in production.
- Set `DEBUG = False` in production.
- Configure `ALLOWED_HOSTS` and trusted origins correctly.
- Enforce server-side authentication, authorization and role checks.
- Validate file type, file size and uploaded content; do not trust file extensions alone.
- Restrict access to resumes and candidate records.
- Apply appropriate retention and deletion policies to candidate data.
- Use secure production storage for uploaded documents.
- Configure CSRF protection and secure cookies.
- Review scraping permissions, website terms and applicable privacy requirements.
- Use a production-ready database and reliable background task infrastructure where required.

The development setup is not automatically production-ready simply because it runs successfully on localhost.

---

## 🛣️ Potential future improvements

The following are possible extensions, not claims about existing functionality:

- Dedicated background workers and a task queue for imports, parsing and email.
- Audit trails for administrative and consultant actions.
- More robust duplicate detection and import error recovery.
- Calendar integration and interview rescheduling workflows.
- Advanced candidate/job matching and explainable eligibility results.
- Automated integration and end-to-end test coverage.
- Deployment automation, monitoring and structured logging.
- Fine-grained permissions and configurable data-retention policies.

---

## 🤝 Contributing

Contributions, bug reports and suggestions are welcome.

1. Fork the repository.
2. Create a focused feature branch.
3. Make and test your changes.
4. Keep documentation and diagrams synchronized with code changes.
5. Submit a pull request describing the change and its verification.

For substantial changes, open an issue first so the proposed direction can be discussed.

---

## 📄 License

See the [`LICENSE`](LICENSE) file for the applicable license and usage terms.

---

<div align="center">

**SmartCruit**  
*Making recruitment workflows more organized, transparent and manageable.*

[Back to top](#smartcruit)

</div>
