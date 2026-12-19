from django.db import models
from django.contrib.auth.models import User


class JobCategory(models.Model):
    category_id = models.AutoField(primary_key=True)
    category_name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.category_name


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
    admin = models.ForeignKey(User, on_delete=models.CASCADE, related_name='import_batches')
    source_name = models.CharField(max_length=255, blank=True)
    source_file = models.FileField(upload_to='imports/', blank=True, null=True)
    source_url = models.URLField(max_length=500, blank=True, null=True)
    file_type = models.CharField(max_length=10, choices=FILE_TYPE_CHOICES)
    records_imported = models.PositiveIntegerField(default=0)
    duplicates_skipped = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    import_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PREVIEW_PENDING')

    def __str__(self):
        return f"Batch #{self.batch_id} ({self.file_type}) - {self.import_status}"


class JobPosting(models.Model):
    STATUS_CHOICES = [
        ('DRAFT_PREVIEW', 'Draft Preview'),
        ('OPEN', 'Open'),
        ('CLOSED', 'Closed'),
    ]

    job_id = models.AutoField(primary_key=True)
    category = models.ForeignKey(JobCategory, on_delete=models.PROTECT, related_name='jobs')
    batch = models.ForeignKey(ImportBatch, on_delete=models.SET_NULL, null=True, blank=True, related_name='jobs')
    company_name = models.CharField(max_length=150)
    job_title = models.CharField(max_length=150)
    description = models.TextField()
    qualifications = models.TextField()
    application_deadline = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.job_title} at {self.company_name}"


class Applicant(models.Model):
    applicant_id = models.AutoField(primary_key=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='applicant_profile')
    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20)
    role = models.CharField(max_length=20, default='APPLICANT')
    qualification = models.CharField(max_length=255)
    resume_path = models.FileField(upload_to='resumes/')
    resume_mime_type = models.CharField(max_length=100, blank=True)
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

    def __str__(self):
        return f"{self.name} ({self.email})"


class Application(models.Model):
    STATUS_CHOICES = [
        ('APPLIED', 'Applied'),
        ('SHORTLISTED', 'Shortlisted'),
        ('SELECTED', 'Selected'),
        ('REJECTED', 'Rejected'),
    ]

    application_id = models.AutoField(primary_key=True)
    applicant = models.ForeignKey(Applicant, on_delete=models.CASCADE, related_name='applications')
    job = models.ForeignKey(JobPosting, on_delete=models.CASCADE, related_name='applications')
    applied_at = models.DateTimeField(auto_now_add=True)
    application_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='APPLIED')
    status_updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['applicant', 'job'], name='unique_applicant_job')
        ]

    def __str__(self):
        return f"{self.applicant.name} -> {self.job.job_title} ({self.application_status})"


class InterviewSlot(models.Model):
    slot_id = models.AutoField(primary_key=True)
    category = models.ForeignKey(JobCategory, on_delete=models.CASCADE, related_name='interview_slots')
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    capacity = models.PositiveIntegerField(default=10)
    booked_count = models.PositiveIntegerField(default=0)

    @property
    def has_space(self):
        return self.booked_count < self.capacity

    def __str__(self):
        return f"{self.category.category_name} | {self.start_time.strftime('%d %b %Y %H:%M')}"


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
    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name='interview')
    slot = models.ForeignKey(InterviewSlot, on_delete=models.CASCADE, related_name='interviews')
    interview_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='SCHEDULED')
    scheduling_mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='AUTO_BATCH')
    scheduled_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Interview: {self.application.applicant.name} ({self.slot})"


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
    applicant = models.ForeignKey(Applicant, on_delete=models.CASCADE, related_name='notifications')
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name='notifications')
    email_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    email_subject = models.CharField(max_length=255)
    email_status = models.CharField(max_length=20, choices=EMAIL_STATUS_CHOICES, default='PENDING')
    retry_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"To {self.applicant.email}: {self.email_subject} [{self.email_status}]"