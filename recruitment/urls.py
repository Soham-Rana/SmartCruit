from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('admin-portal/applicants/<int:app_id>/decision/', views.admin_update_decision, name='admin_update_decision'),
    path('admin-portal/notifications/<int:notif_id>/retry/', views.admin_retry_email, name='admin_retry_email'),

    # Client / Applicant Portal
    path('client/jobs/', views.client_jobs, name='client_jobs'),
    path('client/apply/<int:job_id>/', views.client_apply, name='client_apply'),
    path('client/tracker/', views.client_tracker, name='client_tracker'),
    path('client/parse-resume/',views.parse_resume_ajax,name='parse_resume_ajax'),

    # Admin Portal
    path('admin-portal/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-portal/import/', views.admin_import, name='admin_import'),
    path('admin-portal/schedule/', views.admin_schedule, name='admin_schedule'),
    path('admin-portal/applicants/', views.admin_applicants, name='admin_applicants'),
    path('admin-portal/export/schedule/', views.export_schedule_csv, name='export_schedule_csv'),
    path('admin-portal/export/selected/', views.export_selected_csv, name='export_selected_csv'),
    path('admin-portal/import/confirm/', views.admin_import_confirm, name='admin_import_confirm'),
    path('admin-portal/import/discard/', views.admin_import_discard, name='admin_import_discard'),
    path('admin-portal/import/sample-csv/', views.download_sample_csv, name='download_sample_csv'),
    path('demo-job-board/', views.demo_job_board, name='demo_job_board'),
    path('admin-portal/schedule/auto/', views.admin_auto_schedule, name='admin_auto_schedule'),
    path('admin-portal/schedule/delete/<int:slot_id>/', views.admin_delete_slot, name='admin_delete_slot'),
    path('admin-portal/applicants/<int:applicant_id>/resume/',views.admin_download_resume,name='admin_download_resume'),
]