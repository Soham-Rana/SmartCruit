
from django.urls import path
from . import views

urlpatterns = [
    # Public Portal
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),

    # Employer Portal
    path('employer/register/', views.employer_register, name='employer_register'),
    path('employer/login/', views.employer_login, name='employer_login'),
    path('employer/dashboard/', views.employer_dashboard, name='employer_dashboard'),
    path('employer/jobs/', views.employer_jobs, name='employer_jobs'),
    path('employer/jobs/create/', views.employer_job_create, name='employer_job_create'),
    path('employer/jobs/<int:job_id>/edit/', views.employer_job_edit, name='employer_job_edit'),
    path('employer/jobs/<int:job_id>/status/', views.employer_job_status, name='employer_job_status'),
    path('employer/jobs/<int:job_id>/delete/', views.employer_job_delete, name='employer_job_delete'),
    path('employer/applications/', views.employer_applications, name='employer_applications'),
    path('employer/applications/<int:application_id>/decision/', views.employer_application_decision, name='employer_application_decision'),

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
    path('admin-portal/jobs/', views.admin_job_list, name='admin_job_list'),
    path('admin-portal/jobs/create/', views.admin_job_create, name='admin_job_create'),
    path('admin-portal/jobs/<int:job_id>/edit/', views.admin_job_edit, name='admin_job_edit'),
    path('admin-portal/jobs/<int:job_id>/status/', views.admin_job_status, name='admin_job_status'),
    path('admin-portal/jobs/<int:job_id>/delete/', views.admin_job_delete, name='admin_job_delete'),
    path('admin-portal/applicants/<int:app_id>/decision/',views.admin_update_decision,name='admin_update_decision'),
    path('admin-portal/notifications/<int:notif_id>/retry/',views.admin_retry_email,name='admin_retry_email'),
    path('admin-portal/export/schedule/',views.export_schedule_csv,name='export_schedule_csv'),
    path('admin-portal/export/selected/',views.export_selected_csv,name='export_selected_csv'),
    path('admin-portal/import/confirm/',views.admin_import_confirm,name='admin_import_confirm'),
    path('admin-portal/import/discard/',views.admin_import_discard,name='admin_import_discard'),
    path('admin-portal/import/sample-csv/',views.download_sample_csv,name='download_sample_csv'),
    path('demo-job-board/', views.demo_job_board, name='demo_job_board'),
    path('admin-portal/schedule/auto/',views.admin_auto_schedule,name='admin_auto_schedule'),
    path('admin-portal/schedule/delete/<int:slot_id>/',views.admin_delete_slot,name='admin_delete_slot'),
    path('admin-portal/applicants/<int:applicant_id>/resume/',views.admin_download_resume,name='admin_download_resume'),

    # Admin Employer Verification
    path('admin-portal/employers/', views.admin_employers, name='admin_employers'),
    path('admin-portal/employers/<int:employer_id>/decision/', views.admin_employer_decision, name='admin_employer_decision'),

    # Admin Consultant Management
    path('admin-portal/consultants/',views.admin_consultants,name='admin_consultants'),

    # Admin Authentication
    path('admin/login/',views.admin_login,name='admin_login'),

    # Consultant Authentication
    path('consultant/register/',views.consultant_register,name='consultant_register'),
    path('consultant/login/',views.consultant_login,name='consultant_login'),

    # Consultant Portal
    path('consultant/dashboard/',views.consultant_dashboard,name='consultant_dashboard'),

    # Consultant College Management
    path('consultant/colleges/',views.consultant_colleges,name='consultant_colleges'),
    path('consultant/colleges/add/',views.consultant_add_college,name='consultant_add_college'),

    # Consultant Student Management
    path('consultant/students/',views.consultant_students,name='consultant_students'),
    path('consultant/students/add/',views.consultant_add_student,name='consultant_add_student'),
    path('consultant/students/<int:applicant_id>/',views.consultant_student_detail,name='consultant_student_detail'),
    path('consultant/students/<int:applicant_id>/edit/',views.consultant_edit_student,name='consultant_edit_student'),
    path('consultant/students/<int:applicant_id>/delete/',views.consultant_delete_student,name='consultant_delete_student'),
    path('consultant/students/import/',views.consultant_import_students,name='consultant_import_students'),
    path('consultant/students/import/confirm/',views.consultant_import_confirm,name='consultant_import_confirm'),
    path('consultant/bulk-apply/',views.consultant_bulk_apply,name='consultant_bulk_apply'),
    path('consultant/bulk-apply/confirm/',views.consultant_bulk_apply_confirm,name='consultant_bulk_apply_confirm'),
    path('consultant/cities/search/',views.search_cities,name='search_cities'),
    path('consultant/colleges/by-city/<int:city_id>/',views.get_colleges_by_city,name='get_colleges_by_city'),
]
