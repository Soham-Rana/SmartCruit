
import csv
import os
import mimetypes
import uuid

from functools import wraps
from pathlib import Path
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.files import File
from django.core.files.storage import default_storage
from django.http import (
    HttpResponse,
    JsonResponse,
    FileResponse,
    Http404,
)
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone

from .models import (
    Applicant,
    JobCategory,
    ImportBatch,
    JobPosting,
    Application,
    InterviewSlot,
    Interview,
    Notification,
)

from .services.extractor import (
    extract_from_csv,
    extract_from_pdf,
    extract_from_url,
    parse_deadline,
)

from .services.scheduler import run_auto_schedule_all
from .services.email_service import (
    send_decision_email,
    retry_failed_notification,
)

from .services.resume_parser import parse_resume_file
from .services.scheduling_rules import slot_contains_sunday


ALLOWED_RESUME_EXTS = {'.pdf', '.docx'}
MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


# --------------------------------------------------
# RESUME VALIDATION
# --------------------------------------------------

def validate_resume_file(uploaded_file):

    if not uploaded_file:
        return False, "Please upload your resume (.pdf or .docx)."

    ext = os.path.splitext(uploaded_file.name)[1].lower()

    if ext not in ALLOWED_RESUME_EXTS:
        return False, "Invalid file type. Only .pdf and .docx resumes are allowed."

    if uploaded_file.size > MAX_RESUME_SIZE_BYTES:
        return False, "Resume is too large. Maximum allowed size is 5 MB."

    return True, ""


# --------------------------------------------------
# HOME
# --------------------------------------------------

def home(request):
    return render(request, 'recruitment/home.html', {
        'portal': 'public'
    })


# --------------------------------------------------
# REGISTRATION
# --------------------------------------------------

def register_view(request):

    next_url = request.POST.get(
        'next',
        request.GET.get('next', '')
    ).strip()

    if request.method == 'POST':

        name = request.POST.get('name', '').strip()
        phone = request.POST.get('phone', '').strip()
        email = request.POST.get('email', '').strip().lower()
        qualification = request.POST.get('qualification', '').strip()
        password = request.POST.get('password', '')
        resume = request.FILES.get('resume')

        profile_data = {
            'date_of_birth': request.POST.get('date_of_birth', '').strip(),
            'gender': request.POST.get('gender', '').strip(),
            'address': request.POST.get('address', '').strip(),
            'city': request.POST.get('city', '').strip(),
            'state': request.POST.get('state', '').strip(),
            'country': request.POST.get('country', '').strip(),
            'postal_code': request.POST.get('postal_code', '').strip(),
            'linkedin': request.POST.get('linkedin', '').strip(),
            'github': request.POST.get('github', '').strip(),
            'portfolio': request.POST.get('portfolio', '').strip(),
            'education': [],
            'experience': [],
            'certifications': [],
            'awards': [],
        }

        if not all([name, phone, email, qualification, password]):

            messages.error(
                request,
                "Please fill in all required fields."
            )

            return render(
                request,
                'recruitment/auth/register.html',
                {
                    'portal': 'public',
                    'next': next_url,
                }
            )

        if (
            User.objects.filter(email__iexact=email).exists()
            or Applicant.objects.filter(email__iexact=email).exists()
        ):

            messages.error(
                request,
                "An account with this email already exists. Please log in."
            )

            return render(
                request,
                'recruitment/auth/register.html',
                {
                    'portal': 'public',
                    'next': next_url,
                }
            )

        if len(password) < 8:

            messages.error(
                request,
                "Password must contain at least 8 characters."
            )

            return render(
                request,
                'recruitment/auth/register.html',
                {
                    'portal': 'public',
                    'next': next_url,
                }
            )

        is_valid, err_msg = validate_resume_file(resume)

        if not is_valid:

            messages.error(request, err_msg)

            return render(
                request,
                'recruitment/auth/register.html',
                {
                    'portal': 'public',
                    'next': next_url,
                }
            )

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=name
        )

        applicant = Applicant.objects.create(
            user=user,
            name=name,
            email=email,
            phone=phone,
            role='APPLICANT',
            qualification=qualification,
            resume_path=resume,
            resume_mime_type=getattr(resume, 'content_type', ''),
            resume_size_kb=max(1, resume.size // 1024),
            profile_data=profile_data,
        )

        try:

            parsed = parse_resume_file(resume)

            applicant.parsed_resume_text = parsed.get("text", "")
            applicant.parsed_resume_data = parsed
            applicant.resume_parse_status = "COMPLETED"

            if parsed.get("name"):
                applicant.name = name or parsed["name"]

            if parsed.get("email") and not email:
                applicant.email = parsed["email"]

            applicant.save()

        except Exception as exc:

            applicant.resume_parse_status = "FAILED"
            applicant.save()

            print(f"Resume parsing failed: {exc}")

        login(request, user)

        messages.success(
            request,
            f"Welcome, {name}! Your candidate profile has been created."
        )

        if next_url.startswith('/') and not next_url.startswith('//'):
            return redirect(next_url)

        return redirect('client_jobs')

    return render(
        request,
        'recruitment/auth/register.html',
        {
            'portal': 'public',
            'next': next_url,
        }
    )


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

def login_view(request):

    if request.method == 'POST':

        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        login_role = request.POST.get('login_role', 'client')
        next_url = request.POST.get('next', '').strip()

        user_obj = (
            User.objects.filter(email__iexact=email).first()
            or User.objects.filter(username__iexact=email).first()
        )

        user = (
            authenticate(
                request,
                username=user_obj.username,
                password=password
            )
            if user_obj else None
        )

        if user is None:

            messages.error(
                request,
                "Invalid email or password."
            )

            return render(
                request,
                'recruitment/auth/login.html',
                {
                    'portal': 'public',
                    'next': next_url,
                }
            )

        if login_role == 'admin':

            if not user.is_staff:

                messages.error(
                    request,
                    "Access denied. This account does not have Admin privileges."
                )

                return render(
                    request,
                    'recruitment/auth/login.html',
                    {
                        'portal': 'public',
                        'next': next_url,
                    }
                )

            login(request, user)

            return redirect('admin_dashboard')

        if user.is_staff and not hasattr(user, 'applicant_profile'):

            messages.error(
                request,
                "This is an Admin account. Please switch to the Admin Login tab."
            )

            return render(
                request,
                'recruitment/auth/login.html',
                {
                    'portal': 'public',
                    'next': next_url,
                }
            )

        login(request, user)

        messages.success(
            request,
            f"Welcome back, {user.first_name or user.username}!"
        )

        # Return the candidate to the original application page.
        if next_url.startswith('/') and not next_url.startswith('//'):
            return redirect(next_url)

        return redirect('client_jobs')

    return render(
        request,
        'recruitment/auth/login.html',
        {
            'portal': 'public',
            'next': request.GET.get('next', ''),
        }
    )


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

def logout_view(request):

    logout(request)

    messages.info(
        request,
        "You have been logged out safely."
    )

    return redirect('home')


# --------------------------------------------------
# CLIENT JOB LIST
# --------------------------------------------------

def client_jobs(request):

    today = timezone.localdate()

    jobs = (
        JobPosting.objects
        .filter(
            status='OPEN',
            application_deadline__gte=today
        )
        .select_related('category')
        .order_by('application_deadline')
    )

    categories = (
        JobCategory.objects
        .filter(jobs__in=jobs)
        .distinct()
        .order_by('category_name')
    )

    applied_job_ids = set()
    rejected_job_ids = set()

    if (
        request.user.is_authenticated
        and hasattr(request.user, 'applicant_profile')
    ):

        applicant = request.user.applicant_profile

        applied_job_ids = set(
            Application.objects
            .filter(applicant=applicant)
            .values_list('job_id', flat=True)
        )

        rejected_job_ids = set(
            Application.objects
            .filter(
                applicant=applicant,
                application_status='REJECTED'
            )
            .values_list('job_id', flat=True)
        )

    return render(
        request,
        'recruitment/client/job_list.html',
        {
            'portal': 'client',
            'jobs': jobs,
            'categories': categories,
            'applied_job_ids': applied_job_ids,
            'rejected_job_ids': rejected_job_ids,
        }
    )


# --------------------------------------------------
# RESUME AJAX PARSING
# PUBLIC ENDPOINT: LOGIN NOT REQUIRED
# --------------------------------------------------

def parse_resume_ajax(request):

    if request.method != 'POST':

        return JsonResponse(
            {
                'success': False,
                'error': 'Only POST requests are allowed.'
            },
            status=405
        )

    resume = request.FILES.get('resume')

    if not resume:

        return JsonResponse(
            {
                'success': False,
                'error': 'Please select a resume.'
            },
            status=400
        )

    is_valid, error_message = validate_resume_file(resume)

    if not is_valid:

        return JsonResponse(
            {
                'success': False,
                'error': error_message
            },
            status=400
        )

    try:

        parsed = parse_resume_file(resume)

        print(
            "LINKEDIN FROM PARSER:",
            repr(parsed.get('linkedin'))
        )

        print(
            "GITHUB FROM PARSER:",
            repr(parsed.get('github'))
        )

        data = {

            'name': parsed.get('name', ''),
            'email': parsed.get('email', ''),
            'phone': parsed.get('phone', ''),

            'linkedin': parsed.get('linkedin', ''),
            'github': parsed.get('github', ''),

            'qualification': parsed.get('qualification', ''),
            'college': parsed.get('college', ''),
            'university': parsed.get('university', ''),
            'course': parsed.get('course', ''),
            'passing_year': parsed.get('passing_year', ''),
            'grade': parsed.get('grade', ''),
            'percentage': parsed.get('percentage', ''),

            'skills': parsed.get('skills', ''),
            'education': parsed.get('education', ''),
            'experience': parsed.get('experience', ''),
            'certifications': parsed.get('certifications', ''),
            'awards': parsed.get('awards', ''),
            'projects': parsed.get('projects', ''),
        }

        # Convert extracted values into JSON-safe strings.
        for key, value in data.items():

            if isinstance(value, list):
                data[key] = '\n'.join(str(item) for item in value)

            elif value is None:
                data[key] = ''

            else:
                data[key] = str(value)

        print("FINAL AJAX DATA:", data)

        return JsonResponse(
            {
                'success': True,
                'data': data,
            }
        )

    except Exception as exc:

        print(f"AJAX resume parsing error: {exc}")

        return JsonResponse(
            {
                'success': False,
                'error': (
                    'Could not read this resume. '
                    'Please try another PDF or DOCX file.'
                )
            },
            status=400
        )


# --------------------------------------------------
# CLIENT JOB APPLICATION
# GUESTS CAN OPEN, FILL AND SUBMIT THE FORM.
# LOGIN IS REQUIRED ONLY TO CREATE THE APPLICATION.
# --------------------------------------------------

def client_apply(request, job_id):

    job = get_object_or_404(
        JobPosting.objects.select_related('category'),
        job_id=job_id
    )

    # Check job availability.
    if (
        job.status != 'OPEN'
        or job.application_deadline < timezone.localdate()
    ):

        messages.error(
            request,
            "Sorry, this job posting is closed or its deadline has passed."
        )

        return redirect('client_jobs')

    # Identify authenticated applicant.
    applicant = None

    if request.user.is_authenticated:

        if not hasattr(request.user, 'applicant_profile'):

            messages.error(
                request,
                "Please log in with an Applicant account to apply for jobs."
            )

            return redirect('client_jobs')

        applicant = request.user.applicant_profile

        # Prevent duplicate applications.
        if Application.objects.filter(
            applicant=applicant,
            job=job
        ).exists():

            messages.info(
                request,
                f"You have already applied for {job.job_title}."
            )

            return redirect('client_tracker')

    # --------------------------------------------------
    # POST REQUEST
    # --------------------------------------------------

    if request.method == 'POST':

        # --------------------------------------------------
        # GUEST SUBMISSION
        # --------------------------------------------------

        if not request.user.is_authenticated:

            new_resume = request.FILES.get('resume')

            pending = request.session.get(
                'pending_application',
                {}
            )

            # Validate a newly uploaded resume.
            if new_resume:

                is_valid, err_msg = validate_resume_file(new_resume)

                if not is_valid:

                    messages.error(request, err_msg)

                    return redirect(
                        'client_apply',
                        job_id=job_id
                    )

            # Require either a newly uploaded resume
            # or a previously saved temporary resume.
            elif not pending.get('resume_path'):

                messages.error(
                    request,
                    "Please upload your resume before submitting."
                )

                return redirect(
                    'client_apply',
                    job_id=job_id
                )

            resume_path = pending.get('resume_path')

            # Save a newly uploaded resume temporarily.
            if new_resume:

                # Remove the previous temporary resume if present.
                old_resume_path = pending.get('resume_path')

                if (
                    old_resume_path
                    and default_storage.exists(old_resume_path)
                ):

                    default_storage.delete(old_resume_path)

                extension = Path(new_resume.name).suffix.lower()

                temporary_name = (
                    f"pending_applications/"
                    f"{uuid.uuid4().hex}{extension}"
                )

                resume_path = default_storage.save(
                    temporary_name,
                    new_resume
                )

            # Check that the previously saved resume still exists.
            if (
                not resume_path
                or not default_storage.exists(resume_path)
            ):

                messages.error(
                    request,
                    "Your temporary resume could not be found. "
                    "Please upload it again."
                )

                return redirect(
                    'client_apply',
                    job_id=job_id
                )

            # Preserve all submitted form fields.
            form_data = request.POST.dict()

            form_data.pop('csrfmiddlewaretoken', None)
            form_data.pop('application_mode', None)

            # Store the application temporarily in the session.
            request.session['pending_application'] = {
                'job_id': job_id,
                'form_data': form_data,
                'resume_path': resume_path,
            }

            request.session.modified = True

            messages.info(
                request,
                "Your application details have been saved temporarily. "
                "Please log in to continue."
            )

            # Redirect to login with the application page as next.
            login_url = reverse('login')

            query_string = urlencode({
                'next': reverse(
                    'client_apply',
                    kwargs={'job_id': job_id}
                )
            })

            return redirect(
                f"{login_url}?{query_string}"
            )

        # --------------------------------------------------
        # AUTHENTICATED SUBMISSION
        # --------------------------------------------------

        pending = request.session.get(
            'pending_application',
            {}
        )

        pending_form = {}

        if pending.get('job_id') == job_id:
            pending_form = pending.get('form_data', {})

        # Check whether the candidate uploaded another resume.
        new_resume = request.FILES.get('resume')

        resume_to_use = new_resume

        # Restore the guest resume if no new resume was uploaded.
        if (
            not resume_to_use
            and pending.get('job_id') == job_id
            and pending.get('resume_path')
        ):

            stored_path = pending['resume_path']

            if default_storage.exists(stored_path):

                try:

                    stored_file = default_storage.open(
                        stored_path,
                        'rb'
                    )

                    resume_to_use = File(
                        stored_file,
                        name=Path(stored_path).name
                    )

                except Exception as exc:

                    print(
                        f"Could not restore guest resume: {exc}"
                    )

        # Validate and save resume.
        if resume_to_use:

            is_valid, err_msg = validate_resume_file(resume_to_use)

            if not is_valid:

                messages.error(request, err_msg)

                return redirect(
                    'client_apply',
                    job_id=job_id
                )

            applicant.resume_path = resume_to_use

            applicant.resume_mime_type = (
                getattr(resume_to_use, 'content_type', '')
                or mimetypes.guess_type(resume_to_use.name)[0]
                or 'application/octet-stream'
            )

            applicant.resume_size_kb = max(
                1,
                resume_to_use.size // 1024
            )

            try:

                parsed = parse_resume_file(resume_to_use)

                applicant.parsed_resume_text = parsed.get(
                    'text',
                    ''
                )

                applicant.parsed_resume_data = parsed

                applicant.resume_parse_status = 'COMPLETED'

            except Exception as exc:

                applicant.resume_parse_status = 'FAILED'

                print(
                    f"Resume parsing failed: {exc}"
                )

        # Get values from the current POST.
        # If unavailable, restore values from the guest session.
        def get_application_value(field, default=''):

            value = request.POST.get(field)

            if value is None:
                value = pending_form.get(field, default)

            return value.strip() if isinstance(value, str) else default

        # Save main applicant details.
        applicant.name = get_application_value(
            'name',
            applicant.name
        )

        applicant.email = get_application_value(
            'email',
            applicant.email
        ).lower()

        applicant.phone = get_application_value(
            'phone',
            applicant.phone
        )

        applicant.qualification = get_application_value(
            'qualification',
            applicant.qualification
        )

        # Save the remaining profile information.
        profile_data = applicant.profile_data or {}

        profile_data.update({

            'linkedin': get_application_value('linkedin'),
            'github': get_application_value('github'),
            'portfolio': get_application_value('portfolio'),

            'college': get_application_value('college'),
            'university': get_application_value('university'),
            'course': get_application_value('course'),
            'passing_year': get_application_value('passing_year'),
            'grade': get_application_value('grade'),
            'percentage': get_application_value('percentage'),

            'skills': get_application_value('skills'),
            'education': get_application_value('education'),
            'experience': get_application_value('experience'),
            'certifications': get_application_value('certifications'),
            'awards': get_application_value('awards'),
            'projects': get_application_value('projects'),

        })

        applicant.profile_data = profile_data

        applicant.save()

        # Create the application only after login.
        Application.objects.create(
            applicant=applicant,
            job=job,
            application_status='APPLIED',
        )

        # Delete the temporary guest resume after successful save.
        stored_path = pending.get('resume_path')

        if (
            stored_path
            and default_storage.exists(stored_path)
        ):

            default_storage.delete(stored_path)

        # Remove pending session information.
        if pending.get('job_id') == job_id:

            request.session.pop(
                'pending_application',
                None
            )

        messages.success(
            request,
            f"Application submitted successfully for "
            f"{job.job_title} at {job.company_name}!"
        )

        return redirect('client_tracker')

    # --------------------------------------------------
    # GET REQUEST
    # --------------------------------------------------

    parsed = {}
    profile = {}

    if applicant:

        parsed = applicant.parsed_resume_data or {}
        profile = applicant.profile_data or {}

    # Restore pending guest application after login.
    pending = request.session.get(
        'pending_application',
        {}
    )

    if pending.get('job_id') == job_id:

        pending_form = pending.get('form_data', {})

        # Restore all previously submitted form values.
        for key, value in pending_form.items():

            if value:
                parsed[key] = value

        profile.update(pending_form)

    # Ensure all expected fields exist.
    default_fields = [
        'name',
        'email',
        'phone',
        'qualification',
        'college',
        'university',
        'course',
        'passing_year',
        'grade',
        'percentage',
        'skills',
        'education',
        'experience',
        'certifications',
        'awards',
        'projects',
        'linkedin',
        'github',
        'portfolio',
    ]

    for field in default_fields:
        parsed.setdefault(field, '')

    return render(
        request,
        'recruitment/client/apply.html',
        {
            'portal': 'client',
            'job': job,
            'applicant': applicant,
            'parsed': parsed,
            'profile': profile,
        }
    )


# --------------------------------------------------
# CLIENT APPLICATION TRACKER
# --------------------------------------------------

@login_required(login_url='login')
def client_tracker(request):

    if not hasattr(request.user, 'applicant_profile'):

        messages.error(
            request,
            "Please log in with an Applicant account to view your Status Tracker."
        )

        return redirect('client_jobs')

    applicant = request.user.applicant_profile

    apps = (
        Application.objects
        .filter(applicant=applicant)
        .select_related(
            'job',
            'job__category',
            'interview',
            'interview__slot'
        )
        .prefetch_related('notifications')
        .order_by('-applied_at')
    )

    tracked_apps = []

    for app in apps:

        interview = getattr(app, 'interview', None)

        latest_notif = (
            app.notifications
            .order_by('-sent_at')
            .first()
        )

        if app.application_status == 'SELECTED':
            step = 3

        elif app.application_status == 'SHORTLISTED':
            step = 2

        elif app.application_status == 'REJECTED':
            step = -1

        else:
            step = 1

        if interview and interview.slot:

            start = interview.slot.start_time.strftime(
                '%d %b %Y • %I:%M %p'
            )

            end = interview.slot.end_time.strftime(
                '%I:%M %p'
            )

            slot_text = (
                f"{start} – {end} "
                f"({interview.get_interview_status_display()})"
            )

        else:

            slot_text = "Awaiting interview slot assignment"

        tracked_apps.append({
            'app': app,
            'step': step,
            'slot_text': slot_text,
            'latest_notif': latest_notif,
        })

    return render(
        request,
        'recruitment/client/status_tracker.html',
        {
            'portal': 'client',
            'tracked_apps': tracked_apps,
        }
    )


# --------------------------------------------------
# ADMIN AUTHENTICATION DECORATOR
# --------------------------------------------------

def admin_required(view_func):

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):

        if not request.user.is_authenticated:

            messages.error(
                request,
                "Please log in with an Admin account to access the Admin Portal."
            )

            return redirect('login')

        if not request.user.is_staff:

            messages.error(
                request,
                "Access denied. Admin privileges are required."
            )

            return redirect('client_jobs')

        return view_func(request, *args, **kwargs)

    return _wrapped


# --------------------------------------------------
# ADMIN DASHBOARD
# --------------------------------------------------

@admin_required
def admin_dashboard(request):

    today = timezone.localdate()

    active_jobs_count = JobPosting.objects.filter(
        status='OPEN',
        application_deadline__gte=today
    ).count()

    categories_count = JobCategory.objects.count()

    total_apps_count = Application.objects.count()

    today_apps_count = Application.objects.filter(
        applied_at__date=today
    ).count()

    scheduled_count = Interview.objects.exclude(
        interview_status='CANCELLED'
    ).count()

    selected_count = Application.objects.filter(
        application_status='SELECTED'
    ).count()

    failed_emails_count = Notification.objects.filter(
        email_status='FAILED'
    ).count()

    return render(
        request,
        'recruitment/admin_portal/dashboard.html',
        {
            'portal': 'admin',
            'active_jobs_count': active_jobs_count,
            'categories_count': categories_count,
            'total_apps_count': total_apps_count,
            'today_apps_count': today_apps_count,
            'scheduled_count': scheduled_count,
            'selected_count': selected_count,
            'failed_emails_count': failed_emails_count,
        }
    )


# --------------------------------------------------
# EXPORT INTERVIEW SCHEDULE CSV
# --------------------------------------------------

@admin_required
def export_schedule_csv(request):

    response = HttpResponse(
        content_type='text/csv'
    )

    response['Content-Disposition'] = (
        'attachment; filename="interview_schedule_report.csv"'
    )

    writer = csv.writer(response)

    writer.writerow([
        'Interview ID',
        'Applicant Name',
        'Email',
        'Phone',
        'Job Title',
        'Company',
        'Category',
        'Slot Start',
        'Slot End',
        'Mode',
        'Status'
    ])

    interviews = (
        Interview.objects
        .select_related(
            'application__applicant',
            'application__job__category',
            'slot'
        )
        .order_by('slot__start_time')
    )

    for iv in interviews:

        app = iv.application

        writer.writerow([
            iv.interview_id,
            app.applicant.name,
            app.applicant.email,
            app.applicant.phone,
            app.job.job_title,
            app.job.company_name,
            app.job.category.category_name,
            iv.slot.start_time.strftime('%Y-%m-%d %H:%M'),
            iv.slot.end_time.strftime('%Y-%m-%d %H:%M'),
            iv.scheduling_mode,
            iv.interview_status,
        ])

    return response


# --------------------------------------------------
# EXPORT SELECTED CANDIDATES CSV
# --------------------------------------------------

@admin_required
def export_selected_csv(request):

    response = HttpResponse(
        content_type='text/csv'
    )

    response['Content-Disposition'] = (
        'attachment; filename="selected_candidates_report.csv"'
    )

    writer = csv.writer(response)

    writer.writerow([
        'Application ID',
        'Applicant Name',
        'Email',
        'Phone',
        'Qualification',
        'Job Title',
        'Company',
        'Category',
        'Selected At'
    ])

    selected_apps = (
        Application.objects
        .filter(application_status='SELECTED')
        .select_related('applicant', 'job__category')
        .order_by('-status_updated_at')
    )

    for app in selected_apps:

        writer.writerow([
            app.application_id,
            app.applicant.name,
            app.applicant.email,
            app.applicant.phone,
            app.applicant.qualification,
            app.job.job_title,
            app.job.company_name,
            app.job.category.category_name,
            app.status_updated_at.strftime('%Y-%m-%d %H:%M'),
        ])

    return response


# --------------------------------------------------
# DUPLICATE JOB DETECTION
# --------------------------------------------------

def _annotate_duplicates(rows):

    existing_keys = {

        (
            j.company_name.strip().lower(),
            j.job_title.strip().lower(),
            j.application_deadline.isoformat()
        )

        for j in JobPosting.objects.only(
            'company_name',
            'job_title',
            'application_deadline'
        )
    }

    seen_in_batch = set()

    annotated = []

    for row in rows:

        key = (
            row['company_name'].strip().lower(),
            row['job_title'].strip().lower(),
            row['application_deadline'],
        )

        is_dup = (
            key in existing_keys
            or key in seen_in_batch
        )

        seen_in_batch.add(key)

        row_copy = dict(row)
        row_copy['is_duplicate'] = is_dup

        annotated.append(row_copy)

    return annotated


# --------------------------------------------------
# ADMIN IMPORT JOBS
# --------------------------------------------------

@admin_required
def admin_import(request):

    if request.method == 'POST':

        source_type = request.POST.get(
            'source_type',
            'CSV'
        )

        extracted = []
        source_name = ''
        source_url = None
        uploaded_file = None

        try:

            if source_type == 'CSV':

                uploaded_file = request.FILES.get('csv_file')

                if not uploaded_file:

                    messages.error(
                        request,
                        "Please select a CSV file to upload."
                    )

                    return redirect('admin_import')

                source_name = uploaded_file.name

                extracted = extract_from_csv(uploaded_file)

            elif source_type == 'PDF':

                uploaded_file = request.FILES.get('pdf_file')

                if not uploaded_file:

                    messages.error(
                        request,
                        "Please select a PDF file to upload."
                    )

                    return redirect('admin_import')

                source_name = uploaded_file.name

                extracted = extract_from_pdf(uploaded_file)

            elif source_type == 'URL':

                source_url = request.POST.get(
                    'source_url',
                    ''
                ).strip()

                if not source_url:

                    messages.error(
                        request,
                        "Please enter a valid webpage URL to scrape."
                    )

                    return redirect('admin_import')

                source_name = source_url[:250]

                extracted = extract_from_url(source_url)

        except Exception as exc:

            ImportBatch.objects.create(
                admin=request.user,
                source_name=source_name or source_type,
                source_url=source_url,
                file_type=source_type,
                import_status='FAILED',
            )

            messages.error(
                request,
                f"Extraction failed: {exc}"
            )

            return redirect('admin_import')

        if not extracted:

            messages.warning(
                request,
                "No job records could be extracted from that source. "
                "Try the sample CSV or Demo Job Board URL."
            )

            return redirect('admin_import')

        batch = ImportBatch.objects.create(
            admin=request.user,
            source_name=source_name,
            source_file=uploaded_file,
            source_url=source_url,
            file_type=source_type,
            import_status='PREVIEW_PENDING',
        )

        annotated = _annotate_duplicates(extracted)

        request.session['import_preview'] = {
            'batch_id': batch.batch_id,
            'rows': annotated,
        }

        new_count = sum(
            1 for r in annotated
            if not r['is_duplicate']
        )

        dup_count = sum(
            1 for r in annotated
            if r['is_duplicate']
        )

        messages.success(
            request,
            f"Extracted {len(annotated)} jobs "
            f"({new_count} new, {dup_count} duplicate). "
            f"Review below and click Confirm & Publish."
        )

        return redirect('admin_import')

    preview_data = request.session.get('import_preview')

    preview_rows = (
        preview_data['rows']
        if preview_data else []
    )

    new_count = sum(
        1 for r in preview_rows
        if not r['is_duplicate']
    )

    dup_count = sum(
        1 for r in preview_rows
        if r['is_duplicate']
    )

    batches = (
        ImportBatch.objects
        .select_related('admin')
        .order_by('-uploaded_at')[:10]
    )

    categories = JobCategory.objects.order_by(
        'category_name'
    )

    demo_url = request.build_absolute_uri(
        '/demo-job-board/'
    )

    return render(
        request,
        'recruitment/admin_portal/import_jobs.html',
        {
            'portal': 'admin',
            'preview_rows': preview_rows,
            'new_count': new_count,
            'dup_count': dup_count,
            'batches': batches,
            'categories': categories,
            'demo_url': demo_url,
        }
    )


# --------------------------------------------------
# CONFIRM JOB IMPORT
# --------------------------------------------------

@admin_required
def admin_import_confirm(request):

    if request.method != 'POST':
        return redirect('admin_import')

    preview_data = request.session.get('import_preview')

    if not preview_data:

        messages.warning(
            request,
            "No pending preview to publish."
        )

        return redirect('admin_import')

    batch = ImportBatch.objects.filter(
        batch_id=preview_data['batch_id']
    ).first()

    titles = request.POST.getlist('job_title')
    companies = request.POST.getlist('company_name')
    cats = request.POST.getlist('category')
    deadlines = request.POST.getlist('application_deadline')
    descs = request.POST.getlist('description')
    quals = request.POST.getlist('qualifications')

    imported_count = 0
    skipped_count = 0

    for i in range(len(titles)):

        title = titles[i].strip()
        company = companies[i].strip()

        cat_name = (
            cats[i].strip()
            if i < len(cats)
            else ''
        ) or 'Software Engineering'

        deadline_str = parse_deadline(deadlines[i])

        desc = (
            descs[i].strip()
            if i < len(descs)
            else ''
        )

        qual = (
            quals[i].strip()
            if i < len(quals)
            else ''
        )

        if not title or not company:

            skipped_count += 1
            continue

        exists = JobPosting.objects.filter(
            company_name__iexact=company,
            job_title__iexact=title,
            application_deadline=deadline_str,
        ).exists()

        if exists:

            skipped_count += 1
            continue

        category_obj, _ = JobCategory.objects.get_or_create(
            category_name=cat_name
        )

        JobPosting.objects.create(
            category=category_obj,
            batch=batch,
            company_name=company,
            job_title=title,
            description=desc or f"Role for {title} at {company}.",
            qualifications=qual or "Relevant skills & qualification",
            application_deadline=deadline_str,
            status='OPEN',
        )

        imported_count += 1

    if batch:

        batch.records_imported = imported_count
        batch.duplicates_skipped = skipped_count
        batch.import_status = 'COMPLETED'

        batch.save()

    request.session.pop(
        'import_preview',
        None
    )

    messages.success(
        request,
        f"Published {imported_count} new job(s) to the live Job Board! "
        f"({skipped_count} duplicate(s) skipped.)"
    )

    return redirect('admin_import')


# --------------------------------------------------
# DISCARD IMPORT PREVIEW
# --------------------------------------------------

@admin_required
def admin_import_discard(request):

    preview_data = request.session.pop(
        'import_preview',
        None
    )

    if preview_data:

        ImportBatch.objects.filter(
            batch_id=preview_data['batch_id']
        ).update(
            import_status='FAILED'
        )

    messages.info(
        request,
        "Extraction preview discarded."
    )

    return redirect('admin_import')


# --------------------------------------------------
# DOWNLOAD SAMPLE CSV
# --------------------------------------------------

@admin_required
def download_sample_csv(request):

    response = HttpResponse(
        content_type='text/csv'
    )

    response['Content-Disposition'] = (
        'attachment; filename="sample_jobs_import.csv"'
    )

    writer = csv.writer(response)

    writer.writerow([
        'company_name',
        'job_title',
        'category',
        'qualifications',
        'description',
        'application_deadline'
    ])

    d1 = (
        date.today() + timedelta(days=20)
    ).isoformat()

    d2 = (
        date.today() + timedelta(days=25)
    ).isoformat()

    writer.writerow([
        'Aether AI',
        'Junior ML Engineer',
        'Data Science',
        'Python, PyTorch, SQL',
        'Train and evaluate NLP models.',
        d1
    ])

    writer.writerow([
        'VeriSoft QA',
        'QA Automation Engineer',
        'Software Engineering',
        'Selenium, Pytest, CI/CD',
        'Automate end-to-end web tests.',
        d2
    ])

    writer.writerow([
        'TechNova Solutions',
        'Python Backend Developer',
        'Software Engineering',
        'Python, Django, SQL',
        'Duplicate test row.',
        d1
    ])

    return response


# --------------------------------------------------
# DEMO JOB BOARD
# --------------------------------------------------

def demo_job_board(request):

    d1 = (
        date.today() + timedelta(days=22)
    ).isoformat()

    d2 = (
        date.today() + timedelta(days=28)
    ).isoformat()

    d3 = (
        date.today() + timedelta(days=30)
    ).isoformat()

    demo_listings = [

        {
            'title': 'Full Stack Django Engineer',
            'company': 'CloudPulse Technologies',
            'category': 'Software Engineering',
            'qual': 'Python, Django, JavaScript, REST APIs',
            'desc': 'Develop dual-portal enterprise web apps and REST microservices.',
            'deadline': d1
        },

        {
            'title': 'Business Intelligence Analyst',
            'company': 'MetricWave Corp',
            'category': 'Data Science',
            'qual': 'SQL, Excel, Power BI, Python Pandas',
            'desc': 'Create executive dashboards and automated weekly KPI pipelines.',
            'deadline': d2
        },

        {
            'title': 'Product UI Designer',
            'company': 'StudioNova Digital',
            'category': 'Design & Frontend',
            'qual': 'Figma, CSS3 Animations, Design Systems',
            'desc': 'Design modern light/dark web experiences and interactive prototypes.',
            'deadline': d3
        },

    ]

    return render(
        request,
        'recruitment/demo_job_board.html',
        {
            'demo_listings': demo_listings
        }
    )


# --------------------------------------------------
# ADMIN INTERVIEW SCHEDULING
# --------------------------------------------------

@admin_required
def admin_schedule(request):

    if request.method == 'POST':

        category_id = request.POST.get('category_id')
        start_raw = request.POST.get('start_time')
        end_raw = request.POST.get('end_time')

        capacity_raw = request.POST.get(
            'capacity',
            '10'
        )

        try:

            category = get_object_or_404(
                JobCategory,
                category_id=category_id
            )

            start_dt = datetime.fromisoformat(start_raw)
            end_dt = datetime.fromisoformat(end_raw)

            if timezone.is_naive(start_dt):
                start_dt = timezone.make_aware(start_dt)

            if timezone.is_naive(end_dt):
                end_dt = timezone.make_aware(end_dt)

            capacity = int(capacity_raw)

        except (ValueError, TypeError):

            messages.error(
                request,
                "Please enter valid start time, end time, and capacity."
            )

            return redirect('admin_schedule')

        if end_dt <= start_dt:

            messages.error(
                request,
                "End time must be strictly after start time."
            )

            return redirect('admin_schedule')

        if slot_contains_sunday(start_dt, end_dt):

            messages.error(
                request,
                "Sunday is a non-working day. "
                "Interview slots cannot be created on Sundays "
                "or span across Sunday."
            )

            return redirect('admin_schedule')

        if capacity < 1:

            messages.error(
                request,
                "Capacity must be at least 1."
            )

            return redirect('admin_schedule')

        InterviewSlot.objects.create(
            category=category,
            start_time=start_dt,
            end_time=end_dt,
            capacity=capacity,
            booked_count=0,
        )

        messages.success(
            request,
            f"Created interview slot for "
            f"{category.category_name} (Capacity: {capacity})."
        )

        return redirect('admin_schedule')

    all_slots = (
        InterviewSlot.objects
        .select_related('category')
        .order_by('start_time')
    )

    slots = [
        slot
        for slot in all_slots
        if not slot_contains_sunday(
            slot.start_time,
            slot.end_time
        )
    ]

    categories = JobCategory.objects.order_by(
        'category_name'
    )

    scheduled_interviews = (
        Interview.objects
        .select_related(
            'application__applicant',
            'application__job',
            'slot__category'
        )
        .order_by('-scheduled_at')
    )

    pending_apps_count = Application.objects.filter(
        application_status='APPLIED'
    ).count()

    return render(
        request,
        'recruitment/admin_portal/schedule.html',
        {
            'portal': 'admin',
            'slots': slots,
            'categories': categories,
            'scheduled_interviews': scheduled_interviews,
            'pending_apps_count': pending_apps_count,
        }
    )


# --------------------------------------------------
# ADMIN AUTOMATIC SCHEDULING
# --------------------------------------------------

@admin_required
def admin_auto_schedule(request):

    if request.method == 'POST':

        cat_id = request.POST.get('category_id') or None

        result = run_auto_schedule_all(
            category_id=cat_id
        )

        messages.success(
            request,
            f"Auto-Schedule complete! "
            f"{result['scheduled']} interview(s) scheduled & emailed "
            f"({result['skipped_one_chance']} skipped: already had 1 chance, "
            f"{result['skipped_no_slot']} skipped: no open slot for their category)."
        )

    return redirect('admin_schedule')


# --------------------------------------------------
# ADMIN DELETE INTERVIEW SLOT
# --------------------------------------------------

@admin_required
def admin_delete_slot(request, slot_id):

    if request.method == 'POST':

        slot = get_object_or_404(
            InterviewSlot,
            slot_id=slot_id
        )

        if slot.booked_count > 0:

            messages.error(
                request,
                "Cannot delete a slot that already has scheduled interviews."
            )

        else:

            slot.delete()

            messages.info(
                request,
                "Interview slot removed."
            )

    return redirect('admin_schedule')


# --------------------------------------------------
# ADMIN APPLICANTS
# --------------------------------------------------

@admin_required
def admin_applicants(request):

    status_filter = request.GET.get(
        'status',
        'ALL'
    )

    apps = (
        Application.objects
        .select_related(
            'applicant',
            'job',
            'job__category',
            'interview',
            'interview__slot'
        )
        .prefetch_related('notifications')
        .order_by('-applied_at')
    )

    if status_filter in (
        'APPLIED',
        'SHORTLISTED',
        'SELECTED',
        'REJECTED'
    ):

        apps = apps.filter(
            application_status=status_filter
        )

    applicant_rows = []

    for app in apps:

        interview = getattr(
            app,
            'interview',
            None
        )

        latest_notif = (
            app.notifications
            .order_by('-sent_at')
            .first()
        )

        applicant_rows.append({
            'app': app,
            'interview': interview,
            'latest_notif': latest_notif,
        })

    notifications = (
        Notification.objects
        .select_related(
            'applicant',
            'application__job'
        )
        .order_by('-sent_at')[:30]
    )

    return render(
        request,
        'recruitment/admin_portal/applicants.html',
        {
            'portal': 'admin',
            'applicant_rows': applicant_rows,
            'notifications': notifications,
            'status_filter': status_filter,
        }
    )


# --------------------------------------------------
# ADMIN DOWNLOAD RESUME
# --------------------------------------------------

@admin_required
def admin_download_resume(request, applicant_id):

    applicant = get_object_or_404(
        Applicant,
        applicant_id=applicant_id
    )

    resume = applicant.resume_path

    if not resume or not resume.name:
        raise Http404("Resume not found.")

    file_obj = None

    try:

        if resume.storage.exists(resume.name):

            file_obj = resume.open('rb')

        else:

            base_dir = Path(settings.BASE_DIR).resolve()

            legacy_path = (
                base_dir / resume.name
            ).resolve()

            if base_dir not in legacy_path.parents:
                raise Http404("Invalid resume path.")

            if not legacy_path.is_file():
                raise Http404("Resume file is missing.")

            file_obj = legacy_path.open('rb')

    except (OSError, ValueError):

        raise Http404("Resume file is unavailable.")

    filename = Path(resume.name).name

    content_type = (
        applicant.resume_mime_type
        or mimetypes.guess_type(filename)[0]
        or 'application/octet-stream'
    )

    return FileResponse(
        file_obj,
        as_attachment=False,
        filename=filename,
        content_type=content_type
    )


# --------------------------------------------------
# ADMIN UPDATE APPLICATION DECISION
# --------------------------------------------------

@admin_required
def admin_update_decision(request, app_id):

    if request.method == 'POST':

        app = get_object_or_404(
            Application.objects.select_related(
                'applicant',
                'job'
            ),
            application_id=app_id,
        )

        decision = request.POST.get('decision')

        if decision not in ('SELECTED', 'REJECTED'):

            messages.error(
                request,
                "Invalid decision."
            )

            return redirect('admin_applicants')

        app.application_status = decision

        app.save(
            update_fields=[
                'application_status',
                'status_updated_at'
            ]
        )

        interview = getattr(
            app,
            'interview',
            None
        )

        if (
            interview
            and interview.interview_status == 'SCHEDULED'
        ):

            interview.interview_status = 'COMPLETED'

            interview.save(
                update_fields=['interview_status']
            )

        send_decision_email(
            app,
            decision
        )

        messages.success(
            request,
            f"{app.applicant.name} marked as {decision} "
            f"for {app.job.job_title}. Automated email dispatched!"
        )

    return redirect('admin_applicants')


# --------------------------------------------------
# ADMIN RETRY FAILED EMAIL
# --------------------------------------------------

@admin_required
def admin_retry_email(request, notif_id):

    if request.method == 'POST':

        notif = get_object_or_404(
            Notification.objects.select_related(
                'applicant',
                'application__job'
            ),
            notification_id=notif_id,
        )

        retry_failed_notification(notif)

        messages.info(
            request,
            f"Retrying email delivery to "
            f"{notif.applicant.email} "
            f"(Attempt #{notif.retry_count})..."
        )

    return redirect('admin_applicants')
