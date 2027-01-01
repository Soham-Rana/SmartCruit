
from django.contrib import admin

from .models import (
    ConsultantProfile,
    EmployerProfile,
    JobCategory,
    ImportBatch,
    JobPosting,
    College,
    Applicant,
    StudentConsent,
    StudentImportBatch,
    JobEligibilityCriteria,
    BulkApplicationBatch,
    Application,
    InterviewSlot,
    Interview,
    Notification,
)


@admin.register(JobCategory)
class JobCategoryAdmin(admin.ModelAdmin):
    list_display = ('category_id', 'category_name')
    search_fields = ('category_name',)


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = (
        'batch_id',
        'source_name',
        'file_type',
        'import_status',
        'records_imported',
        'duplicates_skipped',
        'uploaded_at',
    )
    list_filter = ('file_type', 'import_status')
    search_fields = ('source_name',)

class JobEligibilityCriteriaInline(admin.StackedInline):
    model = JobEligibilityCriteria
    extra = 0
    max_num = 1
    can_delete = True

    fields = (
        'minimum_cgpa',
        'maximum_backlogs',
        'eligible_departments',
        'eligible_degrees',
        'eligible_graduation_years',
        'required_skills',
    )

@admin.register(JobPosting)
class JobPostingAdmin(admin.ModelAdmin):
    list_display = (
        'job_id',
        'job_title',
        'company_name',
        'category',
        'status',
        'application_deadline',
        'created_at',
    )
    list_filter = ('status', 'category')
    search_fields = ('job_title', 'company_name')
    inlines = [JobEligibilityCriteriaInline]


@admin.register(ConsultantProfile)
class ConsultantProfileAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'organization_name',
        'user',
        'contact_phone',
        'status',
        'created_at',
    )
    list_filter = ('status',)
    list_editable = ('status',)


@admin.register(College)
class CollegeAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'college_name',
        'consultant',
        'location',
        'created_at',
    )
    search_fields = ('college_name', 'location')
    list_filter = ('consultant',)


@admin.register(Applicant)
class ApplicantAdmin(admin.ModelAdmin):
    list_display = (
        'applicant_id',
        'name',
        'email',
        'phone',
        'college',
        'graduation_year',
        'cgpa',
    )
    list_filter = ('college', 'graduation_year', 'department')
    search_fields = ('name', 'email', 'student_id', 'phone')


@admin.register(StudentConsent)
class StudentConsentAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'applicant',
        'consultant',
        'status',
        'authorization_method',
        'granted_at',
    )
    list_filter = ('status', 'authorization_method')
    search_fields = (
        'applicant__name',
        'applicant__email',
        'consultant__organization_name',
    )


@admin.register(StudentImportBatch)
class StudentImportBatchAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'consultant',
        'college',
        'source_name',
        'file_type',
        'import_status',
        'records_imported',
        'duplicates_skipped',
        'failed_records',
        'uploaded_at',
    )
    list_filter = ('file_type', 'import_status')
    search_fields = (
        'source_name',
        'college__college_name',
        'consultant__organization_name',
    )


@admin.register(JobEligibilityCriteria)
class JobEligibilityCriteriaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'job',
        'minimum_cgpa',
        'maximum_backlogs',
        'updated_at',
    )
    search_fields = ('job__job_title',)


@admin.register(BulkApplicationBatch)
class BulkApplicationBatchAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'consultant',
        'job',
        'total_students',
        'successful',
        'skipped',
        'failed',
        'status',
        'created_at',
    )
    list_filter = ('status', 'created_at')
    search_fields = (
        'consultant__organization_name',
        'job__job_title',
    )


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        'application_id',
        'applicant',
        'job',
        'application_status',
        'submission_source',
        'submitted_by_consultant',
        'applied_at',
    )
    list_filter = (
        'application_status',
        'submission_source',
    )
    search_fields = (
        'applicant__name',
        'applicant__email',
        'job__job_title',
    )


@admin.register(InterviewSlot)
class InterviewSlotAdmin(admin.ModelAdmin):
    list_display = (
        'slot_id',
        'category',
        'start_time',
        'end_time',
        'capacity',
        'booked_count',
        'has_space',
    )
    list_filter = ('category',)
    

@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = (
        'interview_id',
        'application',
        'slot',
        'interview_status',
        'scheduling_mode',
        'scheduled_at',
    )
    list_filter = ('interview_status', 'scheduling_mode')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        'notification_id',
        'applicant',
        'application',
        'email_type',
        'email_status',
        'retry_count',
        'sent_at',
    )
    list_filter = ('email_type', 'email_status')
    search_fields = (
        'applicant__name',
        'applicant__email',
        'email_subject',
    )


@admin.register(EmployerProfile)
class EmployerProfileAdmin(admin.ModelAdmin):
    list_display = ('company_name', 'user', 'industry', 'verification_status', 'created_at')
    list_filter = ('verification_status', 'industry')
    search_fields = ('company_name', 'user__email', 'contact_name')
