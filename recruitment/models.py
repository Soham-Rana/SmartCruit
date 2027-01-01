
from django.db import models
from django.contrib.auth.models import User


# ============================================================
# 1. JOB CATEGORY
# ============================================================

class JobCategory(models.Model):

    category_id = models.AutoField(primary_key=True)

    category_name = models.CharField(
        max_length=100,
        unique=True
    )

    description = models.TextField(blank=True)

    def __str__(self):
        return self.category_name


# ============================================================
# 2. ADMIN IMPORT BATCH
# ============================================================

class ImportBatch(models.Model):

    FILE_TYPE_CHOICES = [
        ('CSV', 'CSV File'),
        ('PDF', 'PDF Document'),
        ('URL', 'Webpage URL'),
    ]

    STATUS_CHOICES = [
        ('PREVIEW_PENDING', 'Preview Pending'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
    ]

    batch_id = models.AutoField(primary_key=True)

    admin = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='import_batches'
    )

    source_name = models.CharField(
        max_length=255,
        blank=True
    )

    source_file = models.FileField(
        upload_to='imports/',
        blank=True,
        null=True
    )

    source_url = models.URLField(
        max_length=500,
        blank=True,
        null=True
    )

    file_type = models.CharField(
        max_length=10,
        choices=FILE_TYPE_CHOICES
    )

    records_imported = models.PositiveIntegerField(default=0)

    duplicates_skipped = models.PositiveIntegerField(default=0)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    import_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PREVIEW_PENDING'
    )

    def __str__(self):
        return (
            f"Batch #{self.batch_id} "
            f"({self.file_type}) - {self.import_status}"
        )


# ============================================================
# 3. EMPLOYER PROFILE
# ============================================================

class EmployerProfile(models.Model):

    VERIFICATION_CHOICES = [
        ('PENDING', 'Pending Verification'),
        ('APPROVED', 'Verified'),
        ('REJECTED', 'Rejected'),
        ('SUSPENDED', 'Suspended'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='employer_profile'
    )
    company_name = models.CharField(max_length=200)
    company_website = models.URLField(blank=True)
    industry = models.CharField(max_length=120, blank=True)
    company_size = models.CharField(max_length=50, blank=True)
    contact_name = models.CharField(max_length=150)
    contact_phone = models.CharField(max_length=20)
    designation = models.CharField(max_length=120, blank=True)
    company_description = models.TextField(blank=True)
    verification_status = models.CharField(
        max_length=20,
        choices=VERIFICATION_CHOICES,
        default='PENDING'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.company_name} ({self.verification_status})"


# ============================================================
# 3. JOB POSTING
# ============================================================

class JobPosting(models.Model):

    STATUS_CHOICES = [
        ('DRAFT_PREVIEW', 'Draft Preview'),
        ('OPEN', 'Open'),
        ('PAUSED', 'Paused'),
        ('CLOSED', 'Closed'),
    ]

    job_id = models.AutoField(primary_key=True)

    category = models.ForeignKey(
        JobCategory,
        on_delete=models.PROTECT,
        related_name='jobs'
    )

    batch = models.ForeignKey(
        ImportBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='jobs'
    )

    company_name = models.CharField(max_length=150)

    employer = models.ForeignKey(
        EmployerProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='jobs'
    )

    job_title = models.CharField(max_length=150)

    description = models.TextField()

    qualifications = models.TextField()

    application_deadline = models.DateField()

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='OPEN'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.job_title} at {self.company_name}"


# ============================================================
# 4. CONSULTANT PROFILE
# ============================================================

class ConsultantProfile(models.Model):

    STATUS_CHOICES = [
        ('PENDING', 'Pending Approval'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('SUSPENDED', 'Suspended'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='consultant_profile'
    )

    organization_name = models.CharField(max_length=200)

    contact_phone = models.CharField(max_length=20)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return (
            f"{self.organization_name} "
            f"({self.status})"
        )


class City(models.Model):
    city_name = models.CharField(max_length=150)
    state_name = models.CharField(max_length=150)

    class Meta:
        ordering = ['city_name']
        constraints = [
            models.UniqueConstraint(
                fields=['city_name', 'state_name'],
                name='unique_city_state'
            )
        ]

    def __str__(self):
        return f"{self.city_name}, {self.state_name}"


class InstitutionDirectory(models.Model):
    city = models.ForeignKey(
        City,
        on_delete=models.CASCADE,
        related_name='institutions'
    )
    college_name = models.CharField(max_length=250)

    class Meta:
        ordering = ['college_name']
        constraints = [
            models.UniqueConstraint(
                fields=['city', 'college_name'],
                name='unique_institution_per_city'
            )
        ]

    def __str__(self):
        return f"{self.college_name} ({self.city})"

# ============================================================
# 5. COLLEGE
# ============================================================

class College(models.Model):

    consultant = models.ForeignKey(
        ConsultantProfile,
        on_delete=models.CASCADE,
        related_name='colleges'
    )

    college_name = models.CharField(max_length=200)

    location = models.CharField(max_length=500)

    # OpenStreetMap object identifier (for example, node:12345).
    # Nullable so existing records remain valid.
    external_place_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        db_index=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    city = models.ForeignKey(
    City,
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name='consultant_colleges'
    )

    directory_entry = models.ForeignKey(
    InstitutionDirectory,
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name='consultant_college_records'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['consultant', 'college_name'],
                name='unique_consultant_college'
            )
        ]

    def __str__(self):
        return (
            f"{self.college_name} - "
            f"{self.consultant.organization_name}"
        )


# ============================================================
# 6. APPLICANT / CENTRAL STUDENT DATABASE
# ============================================================

class Applicant(models.Model):

    applicant_id = models.AutoField(primary_key=True)

    # Optional account:
    # Client applicants have accounts.
    # Consultant-imported students do not need accounts.

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='applicant_profile',
        null=True,
        blank=True
    )

    name = models.CharField(max_length=150)

    email = models.EmailField(unique=True)

    phone = models.CharField(max_length=20)

    role = models.CharField(
        max_length=20,
        default='APPLICANT'
    )

    qualification = models.CharField(max_length=255)

    degree = models.CharField(
        max_length=100,
        blank=True
    )

    # Resume information

    resume_path = models.FileField(
        upload_to='resumes/',
        blank=True,
        null=True
    )

    resume_mime_type = models.CharField(
        max_length=100,
        blank=True
    )

    resume_size_kb = models.PositiveIntegerField(default=0)
    profile_data = models.JSONField(default=dict, blank=True)


    # Resume parsing information

    parsed_resume_text = models.TextField(blank=True)

    parsed_resume_data = models.JSONField(
        default=dict,
        blank=True
    )


    RESUME_PARSE_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
    ]

    resume_parse_status = models.CharField(
        max_length=20,
        choices=RESUME_PARSE_STATUS_CHOICES,
        default='PENDING'
    )

    # College and academic information

    college = models.ForeignKey(
        College,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students'
    )

    student_id = models.CharField(
        max_length=50,
        blank=True
    )

    department = models.CharField(
        max_length=100,
        blank=True
    )

    graduation_year = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    cgpa = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        null=True,
        blank=True
    )

    # NULL means backlog information is unavailable.
    # Zero means verified zero backlogs.

    backlogs = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    skills = models.JSONField(
        default=list,
        blank=True
    )

    def __str__(self):
        return f"{self.name} ({self.email})"


# ============================================================
# 7. STUDENT CONSENT
# ============================================================

class StudentConsent(models.Model):

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('GRANTED', 'Granted'),
        ('REVOKED', 'Revoked'),
    ]

    applicant = models.ForeignKey(
        Applicant,
        on_delete=models.CASCADE,
        related_name='consents'
    )

    consultant = models.ForeignKey(
        ConsultantProfile,
        on_delete=models.CASCADE,
        related_name='student_consents'
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING'
    )

    authorization_method = models.CharField(
        max_length=50,
        blank=True
    )

    evidence_reference = models.CharField(
        max_length=255,
        blank=True
    )

    consent_scope = models.TextField(blank=True)

    policy_version = models.CharField(
        max_length=50,
        blank=True
    )

    granted_at = models.DateTimeField(
        null=True,
        blank=True
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['applicant', 'consultant'],
                name='unique_student_consultant_consent'
            )
        ]

    def __str__(self):
        return (
            f"{self.applicant.name} - "
            f"{self.consultant.organization_name} "
            f"({self.status})"
        )


# ============================================================
# 8. STUDENT IMPORT BATCH
# ============================================================

class StudentImportBatch(models.Model):

    FILE_TYPE_CHOICES = [
        ('CSV', 'CSV File'),
        ('EXCEL', 'Excel File'),
        ('PDF', 'PDF Document'),
        ('URL', 'Webpage URL'),
        ('DOCX', 'Word Document'),
    ]

    STATUS_CHOICES = [
        ('PROCESSING', 'Processing'),
        ('PREVIEW_PENDING', 'Preview Pending'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
    ]

    consultant = models.ForeignKey(
        ConsultantProfile,
        on_delete=models.PROTECT,
        related_name='student_import_batches'
    )

    college = models.ForeignKey(
        College,
        on_delete=models.PROTECT,
        related_name='import_batches'
    )

    source_name = models.CharField(
        max_length=255,
        blank=True
    )

    source_file = models.FileField(
        upload_to='student_imports/',
        blank=True,
        null=True
    )

    source_url = models.URLField(
        max_length=500,
        blank=True,
        null=True
    )

    file_type = models.CharField(
        max_length=10,
        choices=FILE_TYPE_CHOICES
    )

    records_imported = models.PositiveIntegerField(default=0)

    duplicates_skipped = models.PositiveIntegerField(default=0)

    failed_records = models.PositiveIntegerField(default=0)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    import_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PROCESSING'
    )

    def __str__(self):
        return (
            f"Student Import #{self.pk} "
            f"({self.file_type}) - {self.import_status}"
        )


# ============================================================
# 9. JOB ELIGIBILITY CRITERIA
# ============================================================

class JobEligibilityCriteria(models.Model):

    job = models.OneToOneField(
        JobPosting,
        on_delete=models.CASCADE,
        related_name='eligibility_criteria'
    )

    minimum_cgpa = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        null=True,
        blank=True
    )

    maximum_backlogs = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    eligible_departments = models.JSONField(
        default=list,
        blank=True
    )

    eligible_degrees = models.JSONField(
        default=list,
        blank=True
    )

    eligible_graduation_years = models.JSONField(
        default=list,
        blank=True
    )

    required_skills = models.JSONField(
        default=list,
        blank=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Eligibility: {self.job.job_title}"


# ============================================================
# 10. BULK APPLICATION BATCH
# ============================================================

class BulkApplicationBatch(models.Model):

    STATUS_CHOICES = [
        ('PROCESSING', 'Processing'),
        ('COMPLETED', 'Completed'),
        ('PARTIAL', 'Partially Completed'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    ]

    consultant = models.ForeignKey(
        ConsultantProfile,
        on_delete=models.PROTECT,
        related_name='bulk_batches'
    )

    job = models.ForeignKey(
        JobPosting,
        on_delete=models.PROTECT,
        related_name='bulk_batches'
    )

    total_students = models.PositiveIntegerField(default=0)

    successful = models.PositiveIntegerField(default=0)

    skipped = models.PositiveIntegerField(default=0)

    failed = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PROCESSING'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def __str__(self):
        return (
            f"Batch #{self.pk} - "
            f"{self.job.job_title} ({self.status})"
        )


# ============================================================
# 11. APPLICATION
# ============================================================

class Application(models.Model):

    STATUS_CHOICES = [
        ('APPLIED', 'Applied'),
        ('SHORTLISTED', 'Shortlisted'),
        ('SELECTED', 'Selected'),
        ('REJECTED', 'Rejected'),
        ('WITHDRAWN', 'Withdrawn'),
    ]

    SOURCE_CHOICES = [
        ('CLIENT', 'Client'),
        ('CONSULTANT', 'Consultant'),
    ]

    application_id = models.AutoField(primary_key=True)

    applicant = models.ForeignKey(
        Applicant,
        on_delete=models.CASCADE,
        related_name='applications'
    )

    job = models.ForeignKey(
        JobPosting,
        on_delete=models.CASCADE,
        related_name='applications'
    )

    applied_at = models.DateTimeField(auto_now_add=True)

    application_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='APPLIED'
    )

    status_updated_at = models.DateTimeField(auto_now=True)

    submitted_by_consultant = models.ForeignKey(
        ConsultantProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='submitted_applications'
    )

    bulk_batch = models.ForeignKey(
        BulkApplicationBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='applications'
    )

    submission_source = models.CharField(
        max_length=20,
        choices=SOURCE_CHOICES,
        default='CLIENT'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['applicant', 'job'],
                name='unique_applicant_job'
            )
        ]

    def __str__(self):
        return (
            f"{self.applicant.name} -> "
            f"{self.job.job_title} "
            f"({self.application_status})"
        )


# ============================================================
# 12. INTERVIEW SLOT
# ============================================================

class InterviewSlot(models.Model):

    slot_id = models.AutoField(primary_key=True)

    category = models.ForeignKey(
        JobCategory,
        on_delete=models.CASCADE,
        related_name='interview_slots'
    )

    start_time = models.DateTimeField()

    end_time = models.DateTimeField()

    capacity = models.PositiveIntegerField(default=10)

    booked_count = models.PositiveIntegerField(default=0)

    @property
    def has_space(self):
        return self.booked_count < self.capacity

    def __str__(self):
        return (
            f"{self.category.category_name} | "
            f"{self.start_time.strftime('%d %b %Y %H:%M')}"
        )


# ============================================================
# 13. INTERVIEW
# ============================================================

class Interview(models.Model):

    STATUS_CHOICES = [
        ('SCHEDULED', 'Scheduled'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    ]

    MODE_CHOICES = [
        ('AUTO_BATCH', 'Auto Batch'),
        ('MANUAL', 'Manual'),
    ]

    interview_id = models.AutoField(primary_key=True)

    application = models.OneToOneField(
        Application,
        on_delete=models.CASCADE,
        related_name='interview'
    )

    slot = models.ForeignKey(
        InterviewSlot,
        on_delete=models.CASCADE,
        related_name='interviews'
    )

    interview_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='SCHEDULED'
    )

    scheduling_mode = models.CharField(
        max_length=20,
        choices=MODE_CHOICES,
        default='AUTO_BATCH'
    )

    scheduled_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return (
            f"Interview: {self.application.applicant.name} "
            f"({self.slot})"
        )


# ============================================================
# 14. NOTIFICATION
# ============================================================

class Notification(models.Model):

    TYPE_CHOICES = [
        ('INTERVIEW', 'Interview Scheduled'),
        ('SELECTED', 'Candidate Selected'),
        ('REJECTED', 'Candidate Rejected'),
    ]

    EMAIL_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('SENT', 'Sent'),
        ('FAILED', 'Failed'),
    ]

    notification_id = models.AutoField(primary_key=True)

    applicant = models.ForeignKey(
        Applicant,
        on_delete=models.CASCADE,
        related_name='notifications'
    )

    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name='notifications'
    )

    email_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES
    )

    email_subject = models.CharField(max_length=255)

    email_status = models.CharField(
        max_length=20,
        choices=EMAIL_STATUS_CHOICES,
        default='PENDING'
    )

    retry_count = models.PositiveIntegerField(default=0)

    error_message = models.TextField(blank=True)

    sent_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return (
            f"To {self.applicant.email}: "
            f"{self.email_subject} [{self.email_status}]"
        )
