import threading
from django.conf import settings
from django.core.mail import send_mail
from django.db import close_old_connections
from recruitment.models import Notification


def _send_in_background(notification_id, recipient_email, subject, body):
    close_old_connections()
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@smartcruit.local'),
            recipient_list=[recipient_email],
            fail_silently=False,
        )
        Notification.objects.filter(notification_id=notification_id).update(
            email_status='SENT',
            error_message='',
        )
    except Exception as exc:
        Notification.objects.filter(notification_id=notification_id).update(
            email_status='FAILED',
            error_message=str(exc)[:500],
        )
    finally:
        close_old_connections()


def dispatch_email_async(application, email_type, subject, body):
    applicant = application.applicant
    notif = Notification.objects.create(
        applicant=applicant,
        application=application,
        email_type=email_type,
        email_subject=subject,
        email_status='PENDING',
    )
    thread = threading.Thread(
        target=_send_in_background,
        args=(notif.notification_id, applicant.email, subject, body),
        daemon=True,
    )
    thread.start()
    return notif


def send_interview_scheduled_email(application, slot):
    applicant = application.applicant
    job = application.job
    start_str = slot.start_time.strftime('%d %b %Y at %I:%M %p')
    end_str = slot.end_time.strftime('%I:%M %p')
    subject = f"Interview Scheduled: {job.job_title} at {job.company_name}"
    body = (
        f"Hello {applicant.name},\n\n"
        f"Congratulations! Your application for {job.job_title} ({job.category.category_name}) "
        f"at {job.company_name} has been shortlisted.\n\n"
        f"Interview Slot Details:\n"
        f"  - Date & Time: {start_str} - {end_str}\n"
        f"  - Category: {job.category.category_name}\n\n"
        f"You can also view your live progress anytime in the SmartCruit Status Tracker.\n\n"
        f"Best regards,\nSmartCruit Recruitment Team"
    )
    return dispatch_email_async(application, 'INTERVIEW', subject, body)


def send_decision_email(application, decision):
    applicant = application.applicant
    job = application.job
    if decision == 'SELECTED':
        subject = f"Congratulations! Selected for {job.job_title} at {job.company_name}"
        body = (
            f"Hello {applicant.name},\n\n"
            f"We are thrilled to inform you that you have been SELECTED for the role of "
            f"{job.job_title} at {job.company_name}!\n\n"
            f"Our HR team will follow up shortly with onboarding instructions.\n\n"
            f"Best regards,\nSmartCruit Recruitment Team"
        )
    else:
        subject = f"Application Update: {job.job_title} at {job.company_name}"
        body = (
            f"Hello {applicant.name},\n\n"
            f"Thank you for applying for {job.job_title} at {job.company_name}. "
            f"After careful review, we are unable to move forward at this time.\n\n"
            f"We wish you the very best in your career.\n\n"
            f"Best regards,\nSmartCruit Recruitment Team"
        )
    return dispatch_email_async(application, decision, subject, body)


def retry_failed_notification(notification):
    notification.retry_count += 1
    notification.email_status = 'PENDING'
    notification.save(update_fields=['retry_count', 'email_status'])

    app = notification.application
    if notification.email_type == 'INTERVIEW' and hasattr(app, 'interview'):
        slot = app.interview.slot
        body = (
            f"Hello {app.applicant.name},\n\n"
            f"Reminder: Your interview for {app.job.job_title} at {app.job.company_name} "
            f"is scheduled for {slot.start_time.strftime('%d %b %Y at %I:%M %p')}.\n\n"
            f"Best regards,\nSmartCruit Recruitment Team"
        )
    elif notification.email_type == 'SELECTED':
        body = (
            f"Hello {app.applicant.name},\n\n"
            f"Congratulations! You have been SELECTED for {app.job.job_title} at {app.job.company_name}.\n\n"
            f"Best regards,\nSmartCruit Recruitment Team"
        )
    else:
        body = (
            f"Hello {app.applicant.name},\n\n"
            f"Application update for {app.job.job_title} at {app.job.company_name}: "
            f"status is {app.get_application_status_display()}.\n\n"
            f"Best regards,\nSmartCruit Recruitment Team"
        )

    thread = threading.Thread(
        target=_send_in_background,
        args=(notification.notification_id, notification.applicant.email, notification.email_subject, body),
        daemon=True,
    )
    thread.start()