from django.contrib import admin
from .models import (
    JobCategory, ImportBatch, JobPosting, Applicant,
    Application, InterviewSlot, Interview, Notification
)

admin.site.register(JobCategory)
admin.site.register(ImportBatch)
admin.site.register(JobPosting)
admin.site.register(Applicant)
admin.site.register(Application)
admin.site.register(InterviewSlot)
admin.site.register(Interview)
admin.site.register(Notification)