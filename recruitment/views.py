import csv
import mimetypes
import os
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, FileResponse, Http404, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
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
    ConsultantProfile,
    EmployerProfile,
    College,
    BulkApplicationBatch,
    StudentImportBatch,
    JobEligibilityCriteria,
    StudentConsent,
    City,
    InstitutionDirectory,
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

import io
import json
from openpyxl import load_workbook
from django.db import IntegrityError

from .services.student_import_extractor import (
    extract_student_records,
)
import re
import requests

import logging

from django.core.mail import send_mail
from django.conf import settings

import zipfile
from io import BytesIO  

ALLOWED_RESUME_EXTS = {'.pdf', '.docx'}
MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


# ============================================================
# COMMON HELPERS
# ============================================================


def validate_resume_file(uploaded_file):
    if not uploaded_file:
        return False, "Please upload your resume (.pdf or .docx)."

    ext = os.path.splitext(uploaded_file.name)[1].lower()

    if ext not in ALLOWED_RESUME_EXTS:
        return False, "Invalid file type. Only .pdf and .docx resumes are allowed."

    if uploaded_file.size > MAX_RESUME_SIZE_BYTES:
        return False, "Resume is too large. Maximum allowed size is 5 MB."

    if uploaded_file.size == 0:
        return False, "The uploaded file is empty."

    try:
        uploaded_file.seek(0)
        file_data = uploaded_file.read()
        uploaded_file.seek(0)

        if ext == ".pdf":
            # Verify the PDF file signature.
            if not file_data.startswith(b"%PDF-"):
                return False, "Invalid PDF file."

        elif ext == ".docx":
            # DOCX files must be valid ZIP archives.
            with zipfile.ZipFile(BytesIO(file_data)) as docx:
                names = set(docx.namelist())

                if (
                    "[Content_Types].xml" not in names
                    or "word/document.xml" not in names
                ):
                    return False, "Invalid DOCX document."

                # Limit archive complexity and decompressed size.
                if len(names) > 1000:
                    return False, "DOCX contains too many internal files."

                total_uncompressed = sum(
                    info.file_size for info in docx.infolist()
                )

                if total_uncompressed > 20 * 1024 * 1024:
                    return False, "DOCX expands beyond the allowed size."

                if docx.testzip() is not None:
                    return False, "DOCX archive is corrupted."

    except (zipfile.BadZipFile, OSError, RuntimeError, ValueError):
        return False, "The uploaded resume is corrupted or invalid."

    finally:
        uploaded_file.seek(0)

    return True, ""



def parse_student_academic_data(request):
    """
    Validate optional student academic fields.
    Returns (graduation_year, cgpa, backlogs, error_message).
    """

    graduation_year_raw = request.POST.get('graduation_year', '').strip()
    cgpa_raw = request.POST.get('cgpa', '').strip()
    backlogs_raw = request.POST.get('backlogs', '').strip()

    graduation_year = None
    cgpa = None
    backlogs = None

    if graduation_year_raw:
        try:
            graduation_year = int(graduation_year_raw)
            if not 1900 <= graduation_year <= 2200:
                return None, None, None, "Enter a valid graduation year."
        except ValueError:
            return None, None, None, "Graduation year must be a number."

    if cgpa_raw:
        try:
            cgpa = Decimal(cgpa_raw)
            if cgpa < 0 or cgpa > 10:
                return None, None, None, "CGPA must be between 0 and 10."
        except InvalidOperation:
            return None, None, None, "Enter a valid CGPA."

    if backlogs_raw:
        try:
            backlogs = int(backlogs_raw)
            if backlogs < 0:
                return None, None, None, "Backlogs cannot be negative."
        except ValueError:
            return None, None, None, "Backlogs must be a whole number."

    return graduation_year, cgpa, backlogs, None


def get_consultant_college_or_404(consultant, college_id):
    """Only return a college owned by the logged-in consultant."""
    return get_object_or_404(
        College,
        id=college_id,
        consultant=consultant,
    )


# ============================================================
# PUBLIC HOME AND CLIENT REGISTRATION
# ============================================================

def home(request):
    return render(
        request,
        'recruitment/home.html',
        {'portal': 'public'},
    )


def register_view(request):
    next_url = request.POST.get('next', request.GET.get('next', '')).strip()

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
            'education': [], 'experience': [], 'certifications': [], 'awards': [],
        }

        context = {'portal': 'public', 'next': next_url}
        if not all([name, phone, email, qualification, password]):
            messages.error(request, 'Please fill in all required fields.')
            return render(request, 'recruitment/auth/register.html', context)
        if (User.objects.filter(email__iexact=email).exists()
                or Applicant.objects.filter(email__iexact=email).exists()):
            messages.error(request, 'An account with this email already exists. Please log in.')
            return render(request, 'recruitment/auth/register.html', context)
        if len(password) < 8:
            messages.error(request, 'Password must contain at least 8 characters.')
            return render(request, 'recruitment/auth/register.html', context)

        is_valid, err_msg = validate_resume_file(resume)
        if not is_valid:
            messages.error(request, err_msg)
            return render(request, 'recruitment/auth/register.html', context)

        with transaction.atomic():
            user = User.objects.create_user(
                username=email, email=email, password=password, first_name=name,
            )
            applicant = Applicant.objects.create(
                user=user, name=name, email=email, phone=phone,
                role='APPLICANT', qualification=qualification,
                resume_path=resume,
                resume_mime_type=getattr(resume, 'content_type', ''),
                resume_size_kb=max(1, resume.size // 1024),
                profile_data=profile_data,
            )

        try:
            parsed = parse_resume_file(resume)
            applicant.parsed_resume_text = parsed.get('text', '')
            applicant.parsed_resume_data = parsed
            applicant.resume_parse_status = 'COMPLETED'
            applicant.save(update_fields=[
                'parsed_resume_text', 'parsed_resume_data', 'resume_parse_status'
            ])
        except Exception as exc:
            applicant.resume_parse_status = 'FAILED'
            applicant.save(update_fields=['resume_parse_status'])
            print(f'Resume parsing failed: {exc}')

        login(request, user)
        messages.success(request, f'Welcome, {name}! Your candidate profile has been created.')
        if next_url.startswith('/') and not next_url.startswith('//'):
            return redirect(next_url)
        return redirect('client_jobs')

    return render(request, 'recruitment/auth/register.html', {
        'portal': 'public', 'next': next_url,
    })

# ============================================================
# ADMIN REGISTRATION AND LOGIN
# ============================================================

def admin_login(request):

    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect('admin_dashboard')

        messages.error(
            request,
            "Please use an Admin account to access this portal."
        )
        return redirect('login')

    if request.method == 'POST':

        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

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

        if user is None or not user.is_staff:
            messages.error(
                request,
                "Invalid Admin email/username or password."
            )
            return redirect('admin_login')

        login(request, user)

        messages.success(
            request,
            f"Welcome back, Admin ({user.username})!"
        )

        return redirect('admin_dashboard')

    return render(
        request,
        'recruitment/admin_portal/login.html',
        {'portal': 'public'}
    )


# ============================================================
# CONSULTANT REGISTRATION AND LOGIN
# ============================================================

def consultant_register(request):
    if request.user.is_authenticated:
        messages.info(
            request,
            "Please log out before registering another account.",
        )
        return redirect('home')

    if request.method == 'POST':
        organization_name = request.POST.get(
            'organization_name', ''
        ).strip()
        contact_name = request.POST.get('contact_name', '').strip()
        email = request.POST.get('email', '').strip().lower()
        phone = request.POST.get('phone', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not all([
            organization_name,
            contact_name,
            email,
            phone,
            password,
            confirm_password,
        ]):
            messages.error(request, "Please complete all required fields.")

        elif password != confirm_password:
            messages.error(request, "Passwords do not match.")

        elif (
            User.objects.filter(email__iexact=email).exists()
            or User.objects.filter(username__iexact=email).exists()
            or Applicant.objects.filter(email__iexact=email).exists()
        ):
            messages.error(
                request,
                "An account with this email already exists.",
            )

        else:
            try:
                validate_password(password)

                with transaction.atomic():
                    user = User.objects.create_user(
                        username=email,
                        email=email,
                        password=password,
                        first_name=contact_name,
                    )

                    ConsultantProfile.objects.create(
                        user=user,
                        organization_name=organization_name,
                        contact_phone=phone,
                        status='PENDING',
                    )

                messages.success(
                    request,
                    "Registration submitted successfully! "
                    "Your account is awaiting Admin approval.",
                )
                return redirect('consultant_login')

            except ValidationError as exc:
                for error in exc.messages:
                    messages.error(request, error)

            except Exception:
                messages.error(
                    request,
                    "Registration could not be completed. Please try again.",
                )

    return render(
        request,
        'recruitment/consultant/register.html',
        {'portal': 'consultant'},
    )


def consultant_login(request):
    if request.user.is_authenticated:
        if hasattr(request.user, 'consultant_profile'):
            if request.user.consultant_profile.status == 'APPROVED':
                return redirect('consultant_dashboard')

            logout(request)

        else:
            messages.error(request, "Please use a Consultant account.")
            return redirect('login')

    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        user_obj = User.objects.filter(email__iexact=email).first()

        user = (
            authenticate(
                request,
                username=user_obj.username,
                password=password,
            )
            if user_obj else None
        )

        if user is None or not hasattr(user, 'consultant_profile'):
            messages.error(
                request,
                "Invalid Consultant email or password.",
            )
            return redirect('consultant_login')

        profile = user.consultant_profile

        if profile.status == 'PENDING':
            messages.warning(
                request,
                "Your account is awaiting Admin approval.",
            )
            return redirect('consultant_login')

        if profile.status == 'REJECTED':
            messages.error(
                request,
                "Your consultant registration was rejected.",
            )
            return redirect('consultant_login')

        if profile.status == 'SUSPENDED':
            messages.error(
                request,
                "Your Consultant account is suspended.",
            )
            return redirect('consultant_login')

        if profile.status != 'APPROVED':
            messages.error(
                request,
                "Your Consultant account is not approved.",
            )
            return redirect('consultant_login')

        login(request, user)

        messages.success(
            request,
            "Welcome to the Consultant Portal.",
        )
        return redirect('consultant_dashboard')

    return render(
        request,
        'recruitment/consultant/login.html',
        {'portal': 'consultant'},
    )


# ============================================================
# EMPLOYER PORTAL
# ============================================================

def employer_register(request):
    if request.user.is_authenticated:
        if hasattr(request.user, 'employer_profile'):
            return redirect('employer_dashboard')
        messages.error(request, 'Please log out before creating an Employer account.')
        return redirect('home')

    if request.method == 'POST':
        company_name = request.POST.get('company_name', '').strip()
        contact_name = request.POST.get('contact_name', '').strip()
        phone = request.POST.get('phone', '').strip()
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        website = request.POST.get('website', '').strip()
        industry = request.POST.get('industry', '').strip()
        designation = request.POST.get('designation', '').strip()

        if not all([company_name, contact_name, phone, email, password]):
            messages.error(request, 'Complete all required fields.')
        elif User.objects.filter(Q(username__iexact=email) | Q(email__iexact=email)).exists():
            messages.error(request, 'An account with this email already exists.')
        elif len(password) < 8:
            messages.error(request, 'Password must contain at least 8 characters.')
        else:
            try:
                validate_password(password)
                with transaction.atomic():
                    user = User.objects.create_user(
                        username=email, email=email, password=password,
                        first_name=contact_name
                    )
                    EmployerProfile.objects.create(
                        user=user, company_name=company_name,
                        contact_name=contact_name, contact_phone=phone,
                        company_website=website, industry=industry,
                        designation=designation
                    )
                messages.success(request, 'Employer account created. Your company profile is awaiting verification.')
                return redirect('employer_login')
            except ValidationError as exc:
                for error in exc.messages:
                    messages.error(request, error)

    return render(request, 'recruitment/employer/register.html', {'portal': 'employer'})


def employer_login(request):
    if request.user.is_authenticated and hasattr(request.user, 'employer_profile'):
        return redirect('employer_dashboard')
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        user_obj = User.objects.filter(email__iexact=email).first() or User.objects.filter(username__iexact=email).first()
        user = authenticate(request, username=user_obj.username, password=password) if user_obj else None
        if user and hasattr(user, 'employer_profile'):
            login(request, user)
            messages.success(request, f"Welcome, {user.employer_profile.company_name}.")
            return redirect('employer_dashboard')
        messages.error(request, 'Invalid Employer credentials. Use an Employer account.')
    return render(request, 'recruitment/employer/login.html', {'portal': 'employer'})


def employer_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, 'Please sign in to access the Employer Portal.')
            return redirect('employer_login')
        if not hasattr(request.user, 'employer_profile'):
            messages.error(request, 'Employer account access is required.')
            return redirect('home')
        if request.user.employer_profile.verification_status == 'SUSPENDED':
            messages.error(request, 'This Employer account is suspended. Contact SmartCruit support.')
            return redirect('home')
        return view_func(request, *args, **kwargs)
    return _wrapped


@employer_required
def employer_dashboard(request):
    employer = request.user.employer_profile
    jobs = JobPosting.objects.filter(employer=employer).select_related('category').order_by('-created_at')
    applications = Application.objects.filter(job__employer=employer).select_related('job', 'applicant').order_by('-applied_at')
    context = {
        'portal': 'employer', 'employer': employer, 'jobs': jobs[:8],
        'total_jobs': jobs.count(), 'open_jobs': jobs.filter(status='OPEN').count(),
        'total_applications': applications.count(),
        'pending_applications': applications.filter(application_status='APPLIED').count(),
        'recent_applications': applications[:8],
    }
    return render(request, 'recruitment/employer/dashboard.html', context)


@employer_required
def employer_job_create(request):
    employer = request.user.employer_profile
    form_data = None
    if request.method == 'POST':
        title = request.POST.get('job_title', '').strip()
        category_raw = request.POST.get('category', '').strip()
        category = JobCategory.objects.filter(pk=int(category_raw)).first() if category_raw.isdigit() else None
        description = request.POST.get('description', '').strip()
        qualifications = request.POST.get('qualifications', '').strip()
        deadline_raw = request.POST.get('application_deadline', '').strip()
        status = request.POST.get('status', 'DRAFT_PREVIEW')
        errors = []
        if not title:
            errors.append('Job title is required.')
        if not category:
            errors.append('Select a valid job category.')
        if not description:
            errors.append('Job description is required.')
        try:
            deadline = date.fromisoformat(deadline_raw)
            if deadline < timezone.localdate():
                errors.append('Application deadline cannot be in the past.')
        except (ValueError, TypeError):
            deadline = None
            errors.append('Enter a valid application deadline.')
        if status not in ('DRAFT_PREVIEW', 'OPEN'):
            errors.append('Invalid job status.')
        if status == 'OPEN' and employer.verification_status != 'APPROVED':
            errors.append('Your company must be verified before publishing jobs.')

        minimum_cgpa_raw = request.POST.get('minimum_cgpa', '').strip()
        maximum_backlogs_raw = request.POST.get('maximum_backlogs', '').strip()
        try:
            minimum_cgpa = Decimal(minimum_cgpa_raw) if minimum_cgpa_raw else None
            if minimum_cgpa is not None and not Decimal('0') <= minimum_cgpa <= Decimal('10'):
                errors.append('Minimum CGPA must be between 0 and 10.')
        except (InvalidOperation, ValueError):
            minimum_cgpa = None
            errors.append('Enter a valid minimum CGPA.')
        try:
            maximum_backlogs = int(maximum_backlogs_raw) if maximum_backlogs_raw else None
            if maximum_backlogs is not None and maximum_backlogs < 0:
                errors.append('Maximum backlogs cannot be negative.')
        except ValueError:
            maximum_backlogs = None
            errors.append('Maximum backlogs must be a whole number.')
        graduation_years, graduation_year_error = _parse_graduation_years(
            request.POST.get('eligible_graduation_years', '')
        )
        if graduation_year_error:
            errors.append(graduation_year_error)

        if errors:
            for error in errors:
                messages.error(request, error)
            form_data = request.POST
        else:
            with transaction.atomic():
                job = JobPosting.objects.create(
                    category=category, employer=employer, batch=None,
                    company_name=employer.company_name, job_title=title,
                    description=description, qualifications=qualifications,
                    application_deadline=deadline, status=status
                )
                JobEligibilityCriteria.objects.create(
                    job=job,
                    minimum_cgpa=minimum_cgpa,
                    maximum_backlogs=maximum_backlogs,
                    eligible_departments=_parse_job_list(request.POST.get('eligible_departments', '')),
                    eligible_degrees=_parse_job_list(request.POST.get('eligible_degrees', '')),
                    eligible_graduation_years=graduation_years,
                    required_skills=_parse_job_list(request.POST.get('required_skills', '')),
                )
            messages.success(request, 'Job posting created successfully.')
            return redirect('employer_jobs')
    return render(request, 'recruitment/employer/job_form.html', {
        'portal': 'employer', 'employer': employer,
        'categories': JobCategory.objects.order_by('category_name'),
        'is_edit': False, 'form_data': form_data if request.method == 'POST' else None,
    })


@employer_required
def employer_job_edit(request, job_id):
    employer = request.user.employer_profile
    job = get_object_or_404(
        JobPosting.objects.select_related('category'),
        job_id=job_id, employer=employer,
    )
    criteria = JobEligibilityCriteria.objects.filter(job=job).first()

    if request.method == 'POST':
        title = request.POST.get('job_title', '').strip()
        category_raw = request.POST.get('category', '').strip()
        category = JobCategory.objects.filter(pk=int(category_raw)).first() if category_raw.isdigit() else None
        description = request.POST.get('description', '').strip()
        qualifications = request.POST.get('qualifications', '').strip()
        deadline_raw = request.POST.get('application_deadline', '').strip()
        errors = []
        if not title:
            errors.append('Job title is required.')
        if not category:
            errors.append('Select a valid job category.')
        if not description:
            errors.append('Job description is required.')
        try:
            deadline = date.fromisoformat(deadline_raw)
            if job.status == 'OPEN' and deadline < timezone.localdate():
                errors.append('An open job must have a deadline that has not passed.')
        except (ValueError, TypeError):
            deadline = None
            errors.append('Enter a valid application deadline.')

        minimum_cgpa_raw = request.POST.get('minimum_cgpa', '').strip()
        maximum_backlogs_raw = request.POST.get('maximum_backlogs', '').strip()
        try:
            minimum_cgpa = Decimal(minimum_cgpa_raw) if minimum_cgpa_raw else None
            if minimum_cgpa is not None and not Decimal('0') <= minimum_cgpa <= Decimal('10'):
                errors.append('Minimum CGPA must be between 0 and 10.')
        except (InvalidOperation, ValueError):
            minimum_cgpa = None
            errors.append('Enter a valid minimum CGPA.')
        try:
            maximum_backlogs = int(maximum_backlogs_raw) if maximum_backlogs_raw else None
            if maximum_backlogs is not None and maximum_backlogs < 0:
                errors.append('Maximum backlogs cannot be negative.')
        except ValueError:
            maximum_backlogs = None
            errors.append('Maximum backlogs must be a whole number.')
        graduation_years, graduation_year_error = _parse_graduation_years(
            request.POST.get('eligible_graduation_years', '')
        )
        if graduation_year_error:
            errors.append(graduation_year_error)

        if errors:
            for error in errors:
                messages.error(request, error)
            form_data = request.POST
        else:
            with transaction.atomic():
                job.category = category
                job.company_name = employer.company_name
                job.job_title = title
                job.description = description
                job.qualifications = qualifications
                job.application_deadline = deadline
                job.save(update_fields=[
                    'category', 'company_name', 'job_title', 'description',
                    'qualifications', 'application_deadline',
                ])
                criteria, _ = JobEligibilityCriteria.objects.get_or_create(job=job)
                criteria.minimum_cgpa = minimum_cgpa
                criteria.maximum_backlogs = maximum_backlogs
                criteria.eligible_departments = _parse_job_list(request.POST.get('eligible_departments', ''))
                criteria.eligible_degrees = _parse_job_list(request.POST.get('eligible_degrees', ''))
                criteria.eligible_graduation_years = graduation_years
                criteria.required_skills = _parse_job_list(request.POST.get('required_skills', ''))
                criteria.save()
            messages.success(request, 'Job posting updated successfully.')
            return redirect('employer_jobs')
    else:
        form_data = None

    return render(request, 'recruitment/employer/job_form.html', {
        'portal': 'employer', 'employer': employer, 'categories': JobCategory.objects.order_by('category_name'),
        'job': job, 'criteria': criteria, 'is_edit': True, 'form_data': form_data,
    })


@employer_required
def employer_job_status(request, job_id):
    if request.method != 'POST':
        return redirect('employer_jobs')
    employer = request.user.employer_profile
    job = get_object_or_404(JobPosting, job_id=job_id, employer=employer)
    action = request.POST.get('action', '').strip().upper()

    if action == 'PAUSE' and job.status == 'OPEN':
        job.status = 'PAUSED'
    elif action == 'RESUME' and job.status == 'PAUSED':
        if employer.verification_status != 'APPROVED':
            messages.error(request, 'Your company must be verified before reopening a job.')
            return redirect('employer_jobs')
        if job.application_deadline < timezone.localdate():
            messages.error(request, 'This job deadline has passed. Edit the deadline before reopening it.')
            return redirect('employer_jobs')
        job.status = 'OPEN'
    elif action == 'PUBLISH' and job.status == 'DRAFT_PREVIEW':
        if employer.verification_status != 'APPROVED':
            messages.error(request, 'Your company must be verified before publishing a job.')
            return redirect('employer_jobs')
        if job.application_deadline < timezone.localdate():
            messages.error(request, 'This job deadline has passed. Edit the deadline before publishing it.')
            return redirect('employer_jobs')
        job.status = 'OPEN'
    elif action == 'CLOSE' and job.status in ('OPEN', 'PAUSED'):
        job.status = 'CLOSED'
    else:
        messages.error(request, 'That action is not available for this job in its current status.')
        return redirect('employer_jobs')

    job.save(update_fields=['status'])
    messages.success(request, f'"{job.job_title}" is now {job.get_status_display().lower()}.')
    return redirect('employer_jobs')


@employer_required
def employer_job_delete(request, job_id):
    if request.method != 'POST':
        return redirect('employer_jobs')
    job = get_object_or_404(JobPosting, job_id=job_id, employer=request.user.employer_profile)
    application_count = job.applications.count()
    if application_count:
        messages.error(request, f'This job has {application_count} application(s) and cannot be deleted. Close it instead.')
        return redirect('employer_jobs')
    title = job.job_title
    job.delete()
    messages.success(request, f'"{title}" was deleted successfully.')
    return redirect('employer_jobs')


@employer_required
def employer_jobs(request):
    employer = request.user.employer_profile
    jobs = JobPosting.objects.filter(employer=employer).select_related('category').order_by('-created_at')
    return render(request, 'recruitment/employer/jobs.html', {
        'portal': 'employer', 'employer': employer, 'jobs': jobs,
    })

@employer_required
def employer_applications(request):
    employer = request.user.employer_profile
    applications = Application.objects.filter(job__employer=employer).select_related(
        'job', 'applicant'
    ).order_by('-applied_at')
    status_filter = request.GET.get('status', '')
    if status_filter in dict(Application.STATUS_CHOICES):
        applications = applications.filter(application_status=status_filter)
    return render(request, 'recruitment/employer/applications.html', {
        'portal': 'employer', 'employer': employer,
        'applications': applications, 'status_filter': status_filter,
        'status_choices': Application.STATUS_CHOICES,
    })



@employer_required
def employer_application_decision(request, application_id):
    """
    Allows an employer to shortlist or reject an applicant.

    The application status is saved first. An email notification is
    then sent to the applicant informing them of the decision.
    """

    # Only POST requests are allowed to change application decisions.
    if request.method != 'POST':
        return redirect('employer_applications')

    # Retrieve the application belonging to the currently logged-in employer.
    application = get_object_or_404(
        Application.objects.select_related('job'),
        application_id=application_id,
        job__employer=request.user.employer_profile
    )

    decision = request.POST.get('decision', '')

    # Validate the requested decision.
    if decision not in ('SHORTLISTED', 'REJECTED'):
        messages.error(request, 'Invalid application decision.')
        return redirect('employer_applications')

    # Prevent changes to applications that can no longer be modified.
    if application.application_status in ('SELECTED', 'WITHDRAWN'):
        messages.error(
            request,
            'This application can no longer be changed from the Employer Portal.'
        )
        return redirect('employer_applications')

    # Update and save the application status.
    application.application_status = decision
    application.save(update_fields=[
        'application_status',
        'status_updated_at'
    ])

    # Prepare the email notification.
    applicant_email = application.applicant.email
    applicant_name = application.applicant.name
    job_title = application.job.job_title

    if decision == 'SHORTLISTED':
        subject = f'Application Shortlisted - {job_title} | SmartCruit'

        message = (
            f'Dear {applicant_name},\n\n'
            f'Congratulations! Your application for the position of '
            f'{job_title} has been shortlisted.\n\n'
            f'The employer has reviewed your application and decided '
            f'to move you to the next stage of the recruitment process.\n\n'
            f'Please log in to your SmartCruit account for further updates.\n\n'
            f'Best regards,\n'
            f'The SmartCruit Team'
        )

    else:
        subject = f'Application Update - {job_title} | SmartCruit'

        message = (
            f'Dear {applicant_name},\n\n'
            f'Thank you for applying for the position of {job_title}.\n\n'
            f'After reviewing your application, the employer has decided '
            f'not to proceed with your application at this time.\n\n'
            f'We appreciate your interest and encourage you to apply '
            f'for other opportunities on SmartCruit.\n\n'
            f'Best regards,\n'
            f'The SmartCruit Team'
        )

    # Send the notification email.
    try:
        if not applicant_email:
            raise ValueError('Applicant email address is missing.')

        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[applicant_email],
            fail_silently=False,
        )

        messages.success(
            request,
            f"{applicant_name}'s application was {decision.lower()}. "
            f"An email notification has been sent."
        )

    except Exception:
        # Keep the saved application decision even if email delivery fails.
        logging.exception(
            "Failed to send application decision email for application %s",
            application_id
        )

        messages.warning(
            request,
            f"{applicant_name}'s application was {decision.lower()}, "
            f"but the email notification could not be sent. "
            f"Please check your email configuration."
        )

    return redirect('employer_applications')


# ============================================================
# GENERAL LOGIN AND LOGOUT
# ============================================================

def login_view(request):
    next_url = request.POST.get('next', request.GET.get('next', '')).strip()
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        login_role = request.POST.get('login_role', 'client')
        user_obj = (User.objects.filter(email__iexact=email).first()
                    or User.objects.filter(username__iexact=email).first())
        user = (authenticate(request, username=user_obj.username, password=password)
                if user_obj else None)
        context = {'portal': 'public', 'next': next_url}

        if user is None:
            messages.error(request, 'Invalid email or password.')
            return render(request, 'recruitment/auth/login.html', context)
        if hasattr(user, 'consultant_profile'):
            messages.error(request, 'This is a Consultant account. Please use Consultant Login.')
            return render(request, 'recruitment/auth/login.html', context)

        if login_role == 'admin':
            if not user.is_staff:
                messages.error(request, 'Access denied. This account does not have Admin privileges.')
                return render(request, 'recruitment/auth/login.html', context)
            login(request, user)
            messages.success(request, f'Welcome back, Admin ({user.username})!')
            return redirect('admin_dashboard')

        if user.is_staff and not hasattr(user, 'applicant_profile'):
            messages.error(request, 'This is an Admin account. Please switch to the Admin Login tab.')
            return render(request, 'recruitment/auth/login.html', context)
        if not hasattr(user, 'applicant_profile'):
            messages.error(request, 'This account does not have an Applicant profile.')
            return render(request, 'recruitment/auth/login.html', context)

        login(request, user)
        messages.success(request, f'Welcome back, {user.first_name or user.username}!')
        if next_url.startswith('/') and not next_url.startswith('//'):
            return redirect(next_url)
        return redirect('client_jobs')

    return render(request, 'recruitment/auth/login.html', {
        'portal': 'public',
        'next': request.GET.get('next', ''),
    })


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out safely.")
    return redirect('home')


# ============================================================
# CLIENT PORTAL
# ============================================================

def client_jobs(request):
    today = timezone.localdate()

    jobs = (
        JobPosting.objects
        .filter(
            status='OPEN',
            application_deadline__gte=today,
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
                application_status='REJECTED',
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
        },
    )


@login_required(login_url='login')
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


def client_apply(request, job_id):
    if not hasattr(request.user, 'applicant_profile'):
        messages.error(
            request,
            "Please log in with an Applicant account to apply for jobs.",
        )
        return redirect('client_jobs')

    applicant = request.user.applicant_profile
    profile = applicant.profile_data or {}
    parsed = applicant.parsed_resume_data or {}

    job = get_object_or_404(
        JobPosting.objects.select_related('category'),
        job_id=job_id,
    )

    if (
        job.status != 'OPEN'
        or job.application_deadline < timezone.localdate()
    ):
        messages.error(
            request,
            "Sorry, this job posting is closed or its deadline has passed.",
        )
        return redirect('client_jobs')

    if Application.objects.filter(
        applicant=applicant,
        job=job,
    ).exists():
        messages.info(
            request,
            f"You have already applied for {job.job_title}.",
        )
        return redirect('client_tracker')

    if request.method == 'POST':
        new_resume = request.FILES.get('resume')

        if new_resume:
            is_valid, err_msg = validate_resume_file(new_resume)

            if not is_valid:
                messages.error(request, err_msg)
                return render(
                    request,
                    'recruitment/client/apply.html',
                {
                    'portal': 'client',
                    'job': job,
                    'applicant': applicant,
                    'profile': profile,
                    'parsed': parsed,
                }
            )

            applicant.resume_path = new_resume
            applicant.resume_mime_type = getattr(
                new_resume,
                'content_type',
                '',
            )
            applicant.resume_size_kb = max(
                1,
                new_resume.size // 1024,
            )

            try:
                parsed = parse_resume_file(new_resume)

                applicant.parsed_resume_text = parsed["text"]
                applicant.parsed_resume_data = parsed
                applicant.resume_parse_status = "COMPLETED"

            except Exception as exc:
                applicant.parsed_resume_text = ""
                applicant.parsed_resume_data = {}
                applicant.resume_parse_status = "FAILED"
                print(f"Resume parsing failed: {exc}")

            applicant.save()

        if not applicant.resume_path:
            messages.error(
                request,
                "Please upload a resume before submitting your application.",
            )
            return render(
                request,
                'recruitment/client/apply.html',
                {
                    'portal': 'client',
                    'job': job,
                    'applicant': applicant,
                    'profile': profile,
                    'parsed': parsed,
                }
            )

        Application.objects.create(
            applicant=applicant,
            job=job,
            application_status='APPLIED',
        )

        messages.success(
            request,
            f"Application submitted for {job.job_title} at {job.company_name}!",
        )
        return redirect('client_tracker')

    return render(
        request,
        'recruitment/client/apply.html',
        {
            'portal': 'client',
            'job': job,
            'applicant': applicant,
            'profile': profile,
            'parsed': parsed,
        }
    )


@login_required(login_url='login')
def client_tracker(request):
    if not hasattr(request.user, 'applicant_profile'):
        messages.error(
            request,
            "Please log in with an Applicant account to view your Status Tracker.",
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
            'interview__slot',
        )
        .prefetch_related('notifications')
        .order_by('-applied_at')
    )

    tracked_apps = []

    for app in apps:
        interview = getattr(app, 'interview', None)
        latest_notif = app.notifications.order_by('-sent_at').first()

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
            end = interview.slot.end_time.strftime('%I:%M %p')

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
        },
    )


# ============================================================
# ADMIN ACCESS CONTROL AND CONSULTANT APPROVAL
# ============================================================

def admin_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(
                request,
                "Please log in with an Admin account to access the Admin Portal.",
            )
            return redirect('login')

        if not request.user.is_staff:
            messages.error(
                request,
                "Access denied. Admin privileges are required.",
            )
            return redirect('client_jobs')

        return view_func(request, *args, **kwargs)

    return _wrapped


@admin_required
def admin_employers(request):
    employers = EmployerProfile.objects.select_related('user').order_by('-created_at')
    status_filter = request.GET.get('status', '')
    if status_filter in dict(EmployerProfile.VERIFICATION_CHOICES):
        employers = employers.filter(verification_status=status_filter)
    return render(request, 'recruitment/admin_portal/employers.html', {
        'employers': employers, 'status_filter': status_filter,
        'status_choices': EmployerProfile.VERIFICATION_CHOICES,
    })


@admin_required
def admin_employer_decision(request, employer_id):
    if request.method != 'POST':
        return redirect('admin_employers')
    employer = get_object_or_404(EmployerProfile, pk=employer_id)
    decision = request.POST.get('decision', '')
    if decision not in ('APPROVED', 'REJECTED', 'SUSPENDED', 'PENDING'):
        messages.error(request, 'Invalid company verification action.')
    else:
        employer.verification_status = decision
        employer.save(update_fields=['verification_status', 'updated_at'])
        messages.success(request, f'{employer.company_name} status updated to {decision.lower()}.')
    return redirect('admin_employers')


@admin_required
def admin_consultants(request):
    if request.method == 'POST':
        profile_id = request.POST.get('profile_id')
        decision = request.POST.get('decision')

        if decision not in ('APPROVED', 'REJECTED', 'SUSPENDED'):
            messages.error(request, "Invalid approval action.")
            return redirect('admin_consultants')

        profile = get_object_or_404(
            ConsultantProfile,
            id=profile_id,
        )

        profile.status = decision
        profile.save(update_fields=['status'])

        messages.success(
            request,
            f"{profile.organization_name} status updated to {decision}.",
        )

        return redirect('admin_consultants')

    consultants = (
        ConsultantProfile.objects
        .select_related('user')
        .order_by('-created_at')
    )

    return render(
        request,
        'recruitment/admin_portal/consultants.html',
        {
            'portal': 'admin',
            'consultants': consultants,
        },
    )

# ============================================================
# ADMIN DASHBOARD
# ============================================================

@admin_required
def admin_dashboard(request):
    today = timezone.localdate()

    active_jobs_count = JobPosting.objects.filter(
        status='OPEN',
        application_deadline__gte=today,
    ).count()

    categories_count = JobCategory.objects.count()
    total_apps_count = Application.objects.count()

    today_apps_count = Application.objects.filter(
        applied_at__date=today,
    ).count()

    scheduled_count = Interview.objects.exclude(
        interview_status='CANCELLED',
    ).count()

    selected_count = Application.objects.filter(
        application_status='SELECTED',
    ).count()

    failed_emails_count = Notification.objects.filter(
        email_status='FAILED',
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
        },
    )


# ============================================================
# ADMIN CSV EXPORTS
# ============================================================

def _safe_csv_value(value):
    """
    Prevent spreadsheet formula injection in exported CSV files.
    """
    if not isinstance(value, str):
        return value

    dangerous_prefix = ("=", "+", "-", "@", "\t", "\r", "\n")

    check_value = value.lstrip(" \t\r\n\x00\ufeff")

    if (
        value.startswith(("\t", "\r", "\n"))
        or check_value.startswith(dangerous_prefix[:4])
    ):
        return "'" + value

    return value

@admin_required
def export_schedule_csv(request):
    response = HttpResponse(content_type='text/csv')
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
        'Status',
    ])

    interviews = (
        Interview.objects
        .select_related(
            'application__applicant',
            'application__job__category',
            'slot',
        )
        .order_by('slot__start_time')
    )

    for iv in interviews:
        app = iv.application

        writer.writerow([
                _safe_csv_value(value)
                for value in [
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
                ]
            ])

    return response


@admin_required
def export_selected_csv(request):
    response = HttpResponse(content_type='text/csv')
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
        'Selected At',
    ])

    selected_apps = (
        Application.objects
        .filter(application_status='SELECTED')
        .select_related('applicant', 'job__category')
        .order_by('-status_updated_at')
    )

    for app in selected_apps:
        writer.writerow([
            _safe_csv_value(value)
            for value in [
                app.application_id,
                app.applicant.name,
                app.applicant.email,
                app.applicant.phone,
                app.applicant.qualification,
                app.job.job_title,
                app.job.company_name,
                app.job.category.category_name,
                app.status_updated_at.strftime('%Y-%m-%d %H:%M'),
            ]
        ])

    return response


# ============================================================
# ADMIN JOB IMPORT
# ============================================================

def _annotate_duplicates(rows):
    existing_keys = {
        (
            job.company_name.strip().lower(),
            job.job_title.strip().lower(),
            job.application_deadline.isoformat(),
        )
        for job in JobPosting.objects.only(
            'company_name',
            'job_title',
            'application_deadline',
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

        is_duplicate = (
            key in existing_keys
            or key in seen_in_batch
        )

        seen_in_batch.add(key)

        row_copy = dict(row)
        row_copy['is_duplicate'] = is_duplicate
        annotated.append(row_copy)

    return annotated


@admin_required
def admin_import(request):
    if request.method == 'POST':
        source_type = request.POST.get('source_type', 'CSV')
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
                        "Please select a CSV file to upload.",
                    )
                    return redirect('admin_import')

                source_name = uploaded_file.name
                extracted = extract_from_csv(uploaded_file)

            elif source_type == 'PDF':
                uploaded_file = request.FILES.get('pdf_file')

                if not uploaded_file:
                    messages.error(
                        request,
                        "Please select a PDF file to upload.",
                    )
                    return redirect('admin_import')

                source_name = uploaded_file.name
                extracted = extract_from_pdf(uploaded_file)

            elif source_type == 'URL':
                source_url = request.POST.get(
                    'source_url', ''
                ).strip()

                if not source_url:
                    messages.error(
                        request,
                        "Please enter a valid webpage URL to scrape.",
                    )
                    return redirect('admin_import')

                source_name = source_url[:250]
                extracted = extract_from_url(source_url)

            else:
                messages.error(request, "Unsupported import source.")
                return redirect('admin_import')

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
                f"Extraction failed: {exc}",
            )
            return redirect('admin_import')

        if not extracted:
            messages.warning(
                request,
                "No job records could be extracted from that source. "
                "Try the sample CSV or Demo Job Board URL.",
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
            1 for row in annotated
            if not row['is_duplicate']
        )

        duplicate_count = sum(
            1 for row in annotated
            if row['is_duplicate']
        )

        messages.success(
            request,
            f"Extracted {len(annotated)} jobs "
            f"({new_count} new, {duplicate_count} duplicate). "
            "Review below and click Confirm & Publish.",
        )

        return redirect('admin_import')

    preview_data = request.session.get('import_preview')
    preview_rows = preview_data['rows'] if preview_data else []

    new_count = sum(
        1 for row in preview_rows
        if not row['is_duplicate']
    )

    duplicate_count = sum(
        1 for row in preview_rows
        if row['is_duplicate']
    )

    batches = (
        ImportBatch.objects
        .select_related('admin')
        .order_by('-uploaded_at')[:10]
    )

    categories = JobCategory.objects.order_by('category_name')
    demo_url = request.build_absolute_uri('/demo-job-board/')

    return render(
        request,
        'recruitment/admin_portal/import_jobs.html',
        {
            'portal': 'admin',
            'preview_rows': preview_rows,
            'new_count': new_count,
            'dup_count': duplicate_count,
            'batches': batches,
            'categories': categories,
            'demo_url': demo_url,
        },
    )


@admin_required
def admin_import_confirm(request):
    if request.method != 'POST':
        return redirect('admin_import')

    preview_data = request.session.get('import_preview')

    if not preview_data:
        messages.warning(
            request,
            "No pending preview to publish.",
        )
        return redirect('admin_import')

    batch = ImportBatch.objects.filter(
        batch_id=preview_data['batch_id'],
    ).first()

    titles = request.POST.getlist('job_title')
    companies = request.POST.getlist('company_name')
    categories = request.POST.getlist('category')
    deadlines = request.POST.getlist('application_deadline')
    descriptions = request.POST.getlist('description')
    qualifications = request.POST.getlist('qualifications')

    imported_count = 0
    skipped_count = 0

    for i in range(len(titles)):
        title = titles[i].strip()
        company = companies[i].strip()

        category_name = (
            categories[i].strip()
            if i < len(categories)
            else ''
        ) or 'Software Engineering'

        deadline_raw = (
            deadlines[i]
            if i < len(deadlines)
            else ''
        )

        try:
            deadline = parse_deadline(deadline_raw)
        except Exception:
            skipped_count += 1
            continue

        description = (
            descriptions[i].strip()
            if i < len(descriptions)
            else ''
        )

        qualification = (
            qualifications[i].strip()
            if i < len(qualifications)
            else ''
        )

        if not title or not company or not deadline:
            skipped_count += 1
            continue

        exists = JobPosting.objects.filter(
            company_name__iexact=company,
            job_title__iexact=title,
            application_deadline=deadline,
        ).exists()

        if exists:
            skipped_count += 1
            continue

        category_obj, _ = JobCategory.objects.get_or_create(
            category_name=category_name,
        )

        JobPosting.objects.create(
            category=category_obj,
            batch=batch,
            company_name=company,
            job_title=title,
            description=(
                description
                or f"Role for {title} at {company}."
            ),
            qualifications=(
                qualification
                or "Relevant skills & qualification"
            ),
            application_deadline=deadline,
            status='OPEN',
        )

        imported_count += 1

    if batch:
        batch.records_imported = imported_count
        batch.duplicates_skipped = skipped_count
        batch.import_status = 'COMPLETED'
        batch.save()

    request.session.pop('import_preview', None)

    messages.success(
        request,
        f"Published {imported_count} new job(s) to the live Job Board! "
        f"({skipped_count} duplicate or invalid record(s) skipped.)",
    )

    return redirect('admin_import')


@admin_required
def admin_import_discard(request):
    if request.method != 'POST':
        return redirect('admin_import')

    preview_data = request.session.pop('import_preview', None)

    if preview_data:
        ImportBatch.objects.filter(
            batch_id=preview_data['batch_id'],
        ).update(import_status='FAILED')

    messages.info(request, "Extraction preview discarded.")
    return redirect('admin_import')


def _job_management_context(job=None):
    criteria = None

    if job:
        criteria = JobEligibilityCriteria.objects.filter(
            job=job
        ).first()

    return {
        'job': job,
        'categories': JobCategory.objects.order_by('category_name'),
        'criteria': criteria,
        'criteria_values': _job_criteria_form_values(criteria),
    }


def _parse_job_list(value):
    """
    Accept comma-separated or newline-separated values.
    Store them as a clean list in the JSONField.
    """
    if not value:
        return []

    return [
        item.strip()
        for item in value.replace(',', '\n').splitlines()
        if item.strip()
    ]


def _parse_graduation_years(value):
    """Parse individual years or ranges such as 2024-2027."""
    import re

    if not value or not value.strip():
        return [], None

    tokens = [part.strip() for part in re.split(r'[,;\n]+', value) if part.strip()]
    years = []
    for token in tokens:
        match = re.fullmatch(r'(\d{4})\s*[-–]\s*(\d{4})', token)
        if match:
            start, end = map(int, match.groups())
            if start > end or start < 1900 or end > 2200:
                return [], 'Enter valid graduation years or year ranges (for example, 2024-2027). '
            years.extend(range(start, end + 1))
            continue
        if not re.fullmatch(r'\d{4}', token):
            return [], 'Enter graduation years as four-digit years, separated by commas or new lines.'
        year = int(token)
        if not 1900 <= year <= 2200:
            return [], 'Enter valid graduation years.'
        years.append(year)

    return list(dict.fromkeys(years)), None


def _job_criteria_form_values(criteria):
    if not criteria:
        return {
            'minimum_cgpa': '',
            'maximum_backlogs': '',
            'eligible_departments': '',
            'eligible_degrees': '',
            'eligible_graduation_years': '',
            'required_skills': '',
        }

    return {
        'minimum_cgpa': (
            criteria.minimum_cgpa
            if criteria.minimum_cgpa is not None
            else ''
        ),
        'maximum_backlogs': (
            criteria.maximum_backlogs
            if criteria.maximum_backlogs is not None
            else ''
        ),
        'eligible_departments': '\n'.join(
            criteria.eligible_departments or []
        ),
        'eligible_degrees': '\n'.join(
            criteria.eligible_degrees or []
        ),
        'eligible_graduation_years': '\n'.join(
            str(year)
            for year in (criteria.eligible_graduation_years or [])
        ),
        'required_skills': '\n'.join(
            criteria.required_skills or []
        ),
    }


@admin_required
def admin_job_list(request):
    jobs = JobPosting.objects.select_related(
        'category',
        'batch',
    ).order_by('-created_at')

    search = request.GET.get('search', '').strip()
    status_filter = request.GET.get('status', '').strip()
    category_filter = request.GET.get('category', '').strip()
    source_filter = request.GET.get('source', '').strip()

    if search:
        jobs = jobs.filter(
            Q(job_title__icontains=search)
            | Q(company_name__icontains=search)
            | Q(description__icontains=search)
        )

    if status_filter in dict(JobPosting.STATUS_CHOICES):
        jobs = jobs.filter(status=status_filter)

    if category_filter.isdigit():
        jobs = jobs.filter(category_id=int(category_filter))

    if source_filter == 'MANUAL':
        jobs = jobs.filter(batch__isnull=True)
    elif source_filter == 'IMPORTED':
        jobs = jobs.filter(batch__isnull=False)

    return render(
        request,
        'recruitment/admin_portal/job_list.html',
        {
            'jobs': jobs,
            'categories': JobCategory.objects.order_by('category_name'),
            'search': search,
            'status_filter': status_filter,
            'category_filter': category_filter,
            'source_filter': source_filter,
        },
    )


@admin_required
def admin_job_create(request):
    if request.method == 'POST':
        title = request.POST.get('job_title', '').strip()
        company = request.POST.get('company_name', '').strip()
        category_id = request.POST.get('category', '').strip()
        description = request.POST.get('description', '').strip()
        qualifications = request.POST.get('qualifications', '').strip()
        deadline_raw = request.POST.get('application_deadline', '').strip()
        status = request.POST.get('status', 'DRAFT_PREVIEW').strip()

        errors = []

        if not title:
            errors.append('Job title is required.')

        if not company:
            errors.append('Company name is required.')

        category = JobCategory.objects.filter(
            pk=category_id
        ).first()

        if not category:
            errors.append('Select a valid job category.')

        try:
            deadline = date.fromisoformat(deadline_raw)
        except (ValueError, TypeError):
            deadline = None
            errors.append('Enter a valid application deadline.')

        if status not in dict(JobPosting.STATUS_CHOICES):
            errors.append('Select a valid job status.')

        minimum_cgpa_raw = request.POST.get('minimum_cgpa', '').strip()
        maximum_backlogs_raw = request.POST.get('maximum_backlogs', '').strip()

        try:
            minimum_cgpa = (
                Decimal(minimum_cgpa_raw)
                if minimum_cgpa_raw
                else None
            )
            if minimum_cgpa is not None and not (
                Decimal('0') <= minimum_cgpa <= Decimal('10')
            ):
                errors.append('Minimum CGPA must be between 0 and 10.')
        except (InvalidOperation, ValueError):
            minimum_cgpa = None
            errors.append('Enter a valid minimum CGPA.')

        try:
            maximum_backlogs = (
                int(maximum_backlogs_raw)
                if maximum_backlogs_raw
                else None
            )
            if maximum_backlogs is not None and maximum_backlogs < 0:
                errors.append('Maximum backlogs cannot be negative.')
        except ValueError:
            maximum_backlogs = None
            errors.append('Maximum backlogs must be a whole number.')

        graduation_years = _parse_job_list(
            request.POST.get('eligible_graduation_years', '')
        )

        try:
            graduation_years = [int(year) for year in graduation_years]
            if any(year < 1900 or year > 2200 for year in graduation_years):
                errors.append('Enter valid graduation years.')
        except ValueError:
            graduation_years = []
            errors.append('Graduation years must contain numbers only.')

        if errors:
            for error in errors:
                messages.error(request, error)

            return render(
                request,
                'recruitment/admin_portal/job_form.html',
                {
                    **_job_management_context(),
                    'form_data': request.POST,
                    'page_title': 'Create Job Advertisement',
                    'is_edit': False,
                },
            )

        with transaction.atomic():
            job = JobPosting.objects.create(
                category=category,
                batch=None,
                company_name=company,
                job_title=title,
                description=description,
                qualifications=qualifications,
                application_deadline=deadline,
                status=status,
            )

            JobEligibilityCriteria.objects.create(
                job=job,
                minimum_cgpa=minimum_cgpa,
                maximum_backlogs=maximum_backlogs,
                eligible_departments=_parse_job_list(
                    request.POST.get('eligible_departments', '')
                ),
                eligible_degrees=_parse_job_list(
                    request.POST.get('eligible_degrees', '')
                ),
                eligible_graduation_years=graduation_years,
                required_skills=_parse_job_list(
                    request.POST.get('required_skills', '')
                ),
            )

        messages.success(
            request,
            f'"{job.job_title}" at {job.company_name} was created successfully.'
        )
        return redirect('admin_job_list')

    return render(
        request,
        'recruitment/admin_portal/job_form.html',
        {
            **_job_management_context(),
            'page_title': 'Create Job Advertisement',
            'is_edit': False,
        },
    )


@admin_required
def admin_job_edit(request, job_id):
    job = get_object_or_404(
        JobPosting.objects.select_related('category'),
        job_id=job_id,
    )

    criteria = JobEligibilityCriteria.objects.filter(job=job).first()

    if request.method == 'POST':
        title = request.POST.get('job_title', '').strip()
        company = request.POST.get('company_name', '').strip()
        category_id = request.POST.get('category', '').strip()
        description = request.POST.get('description', '').strip()
        qualifications = request.POST.get('qualifications', '').strip()
        deadline_raw = request.POST.get('application_deadline', '').strip()
        status = request.POST.get('status', '').strip()

        errors = []

        if not title:
            errors.append('Job title is required.')

        if not company:
            errors.append('Company name is required.')

        category = JobCategory.objects.filter(pk=category_id).first()

        if not category:
            errors.append('Select a valid job category.')

        try:
            deadline = date.fromisoformat(deadline_raw)
        except (ValueError, TypeError):
            deadline = None
            errors.append('Enter a valid application deadline.')

        if status not in dict(JobPosting.STATUS_CHOICES):
            errors.append('Select a valid job status.')

        minimum_cgpa_raw = request.POST.get('minimum_cgpa', '').strip()
        maximum_backlogs_raw = request.POST.get('maximum_backlogs', '').strip()

        try:
            minimum_cgpa = (
                Decimal(minimum_cgpa_raw)
                if minimum_cgpa_raw
                else None
            )
            if minimum_cgpa is not None and not (
                Decimal('0') <= minimum_cgpa <= Decimal('10')
            ):
                errors.append('Minimum CGPA must be between 0 and 10.')
        except (InvalidOperation, ValueError):
            minimum_cgpa = None
            errors.append('Enter a valid minimum CGPA.')

        try:
            maximum_backlogs = (
                int(maximum_backlogs_raw)
                if maximum_backlogs_raw
                else None
            )
            if maximum_backlogs is not None and maximum_backlogs < 0:
                errors.append('Maximum backlogs cannot be negative.')
        except ValueError:
            maximum_backlogs = None
            errors.append('Maximum backlogs must be a whole number.')

        graduation_years = _parse_job_list(
            request.POST.get('eligible_graduation_years', '')
        )

        try:
            graduation_years = [int(year) for year in graduation_years]
            if any(year < 1900 or year > 2200 for year in graduation_years):
                errors.append('Enter valid graduation years.')
        except ValueError:
            graduation_years = []
            errors.append('Graduation years must contain numbers only.')

        if errors:
            for error in errors:
                messages.error(request, error)

            return render(
                request,
                'recruitment/admin_portal/job_form.html',
                {
                    **_job_management_context(job),
                    'form_data': request.POST,
                    'page_title': 'Edit Job Advertisement',
                    'is_edit': True,
                },
            )

        with transaction.atomic():
            job.category = category
            job.company_name = company
            job.job_title = title
            job.description = description
            job.qualifications = qualifications
            job.application_deadline = deadline
            job.status = status
            job.save()

            criteria, _ = JobEligibilityCriteria.objects.get_or_create(
                job=job
            )

            criteria.minimum_cgpa = minimum_cgpa
            criteria.maximum_backlogs = maximum_backlogs
            criteria.eligible_departments = _parse_job_list(
                request.POST.get('eligible_departments', '')
            )
            criteria.eligible_degrees = _parse_job_list(
                request.POST.get('eligible_degrees', '')
            )
            criteria.eligible_graduation_years = graduation_years
            criteria.required_skills = _parse_job_list(
                request.POST.get('required_skills', '')
            )
            criteria.save()

        messages.success(request, 'Job advertisement updated successfully.')
        return redirect('admin_job_list')

    return render(
        request,
        'recruitment/admin_portal/job_form.html',
        {
            **_job_management_context(job),
            'page_title': 'Edit Job Advertisement',
            'is_edit': True,
        },
    )


@admin_required
def admin_job_status(request, job_id):
    if request.method != 'POST':
        return redirect('admin_job_list')

    job = get_object_or_404(JobPosting, job_id=job_id)
    new_status = request.POST.get('status', '').strip()

    if new_status not in dict(JobPosting.STATUS_CHOICES):
        messages.error(request, 'Invalid job status.')
    else:
        job.status = new_status
        job.save(update_fields=['status'])

        messages.success(
            request,
            f'"{job.job_title}" status changed to {job.get_status_display()}.'
        )

    return redirect('admin_job_list')


@admin_required
def admin_job_delete(request, job_id):
    job = get_object_or_404(JobPosting, job_id=job_id)

    if request.method != 'POST':
        return redirect('admin_job_list')

    application_count = job.applications.count()

    if application_count:
        messages.error(
            request,
            f'This job has {application_count} application(s). '
            'It cannot be deleted. Close the job instead.'
        )
        return redirect('admin_job_list')

    job_title = job.job_title
    job.delete()

    messages.success(
        request,
        f'"{job_title}" was deleted successfully.'
    )
    return redirect('admin_job_list')


@admin_required
def download_sample_csv(request):
    response = HttpResponse(content_type='text/csv')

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
        'application_deadline',
    ])

    date_one = (
        date.today() + timedelta(days=20)
    ).isoformat()

    date_two = (
        date.today() + timedelta(days=25)
    ).isoformat()

    writer.writerow([
        'Aether AI',
        'Junior ML Engineer',
        'Data Science',
        'Python, PyTorch, SQL',
        'Train and evaluate NLP models.',
        date_one,
    ])

    writer.writerow([
        'VeriSoft QA',
        'QA Automation Engineer',
        'Software Engineering',
        'Selenium, Pytest, CI/CD',
        'Automate end-to-end web tests.',
        date_two,
    ])

    writer.writerow([
        'TechNova Solutions',
        'Python Backend Developer',
        'Software Engineering',
        'Python, Django, SQL',
        'Duplicate test row.',
        date_one,
    ])

    return response


# ============================================================
# CONSULTANT ACCESS CONTROL
# ============================================================

def consultant_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(
                request,
                "Please log in as a Consultant.",
            )
            return redirect('consultant_login')

        if not hasattr(request.user, 'consultant_profile'):
            messages.error(
                request,
                "Consultant account required.",
            )
            return redirect('login')

        if request.user.consultant_profile.status != 'APPROVED':
            logout(request)
            messages.error(
                request,
                "Your Consultant account is not approved.",
            )
            return redirect('consultant_login')

        return view_func(request, *args, **kwargs)

    return _wrapped


# ============================================================
# CONSULTANT DASHBOARD
# ============================================================

@consultant_required
def consultant_dashboard(request):
    consultant = request.user.consultant_profile

    colleges = College.objects.filter(
        consultant=consultant,
    )

    students_count = Applicant.objects.filter(
        college__consultant=consultant,
    ).count()

    applications_count = Application.objects.filter(
        submitted_by_consultant=consultant,
    ).count()

    batches_count = BulkApplicationBatch.objects.filter(
        consultant=consultant,
    ).count()

    return render(
        request,
        'recruitment/consultant/dashboard.html',
        {
            'portal': 'consultant',
            'consultant': consultant,
            'colleges': colleges,
            'college_count': colleges.count(),
            'student_count': students_count,
            'application_count': applications_count,
            'batches_count': batches_count,
        },
    )


# ============================================================
# CONSULTANT COLLEGE MANAGEMENT
# ============================================================

@consultant_required
def consultant_colleges(request):
    consultant = request.user.consultant_profile

    colleges = (
        College.objects
        .filter(consultant=consultant)
        .order_by('college_name')
    )

    return render(
        request,
        'recruitment/consultant/colleges.html',
        {
            'portal': 'consultant',
            'consultant': consultant,
            'colleges': colleges,
        },
    )


@consultant_required
def consultant_add_college(request):
    """Add a consultant-owned college selected from worldwide OSM search."""
    consultant = request.user.consultant_profile

    if request.method == 'POST':
        city_name = request.POST.get('city_name', '').strip()
        city_lat = request.POST.get('city_lat', '').strip()
        city_lon = request.POST.get('city_lon', '').strip()
        institution_id = request.POST.get('college_name', '').strip()
        college_name = request.POST.get('college_label', '').strip()
        location = request.POST.get('college_location', '').strip()

        if not all([city_name, city_lat, city_lon, institution_id, college_name, location]):
            messages.error(request, 'Please select both a city and an institution from the search suggestions.')
            return redirect('consultant_add_college')

        try:
            latitude = float(city_lat)
            longitude = float(city_lon)
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError('Coordinates out of range')
        except (TypeError, ValueError):
            messages.error(request, 'The selected city location is invalid. Please select it again.')
            return redirect('consultant_add_college')

        # The OSM object ID is the stable external identifier. Names and
        # addresses are supplied from the OSM-backed search result and shown
        # with OpenStreetMap attribution in the form.
        duplicate = College.objects.filter(consultant=consultant).filter(
            Q(external_place_id=institution_id)
            | Q(college_name__iexact=college_name, location__iexact=location)
        ).exists()

        if duplicate:
            messages.error(request, 'You have already added this institution.')
        else:
            College.objects.create(
                consultant=consultant,
                college_name=college_name[:200],
                location=location[:500],
                external_place_id=institution_id[:255],
            )
            messages.success(request, f'{college_name} was added successfully.')
            return redirect('consultant_colleges')

    return render(
        request,
        'recruitment/consultant/add_college.html',
        {'portal': 'consultant'},
    )


@consultant_required


# ============================================================
# CONSULTANT STUDENT MANAGEMENT
# ============================================================


@consultant_required
def consultant_students(request):
    consultant = request.user.consultant_profile

    colleges = College.objects.filter(
        consultant=consultant
    ).order_by('college_name')

    students = (
        Applicant.objects
        .filter(college__consultant=consultant)
        .select_related('college')
        .order_by('name')
    )

    search_query = request.GET.get('q', '').strip()
    selected_college = request.GET.get('college', '').strip()

    if search_query:
        students = students.filter(
            Q(name__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(student_id__icontains=search_query)
            | Q(department__icontains=search_query)
        )

    if selected_college:
        if selected_college.isdigit():
            students = students.filter(
                college_id=int(selected_college)
            )
        else:
            students = students.none()

    student_count = students.count()

    return render(
        request,
        'recruitment/consultant/students.html',
        {
            'portal': 'consultant',
            'students': students,
            'colleges': colleges,
            'student_count': student_count,
            'search_query': search_query,
            'selected_college': selected_college,
        },
    )


@consultant_required
def consultant_add_student(request):
    consultant = request.user.consultant_profile

    colleges = College.objects.filter(
        consultant=consultant,
    ).order_by('college_name')

    form_data = {}

    if request.method == 'POST':
        form_data = request.POST.dict()

        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip().lower()
        phone = request.POST.get('phone', '').strip()
        qualification = request.POST.get('qualification', '').strip()
        degree = request.POST.get('degree', '').strip()
        student_id = request.POST.get('student_id', '').strip()
        department = request.POST.get('department', '').strip()
        skills_raw = request.POST.get('skills', '').strip()
        college_id = request.POST.get('college', '').strip()

        graduation_year, cgpa, backlogs, academic_error = (
            parse_student_academic_data(request)
        )

        college = None

        if college_id:
            if college_id.isdigit():
                college = College.objects.filter(
                    id=int(college_id),
                    consultant=consultant,
                ).first()

            if not college:
                messages.error(request, "Please select a valid college.")

        if not all([name, email, phone, qualification, college]):
            messages.error(
                request,
                "Name, email, phone, qualification and college are required.",
            )

        elif Applicant.objects.filter(email__iexact=email).exists():
            messages.error(
                request,
                "A student with this email already exists in the system.",
            )

        elif academic_error:
            messages.error(request, academic_error)

        else:
            skills = [
                skill.strip()
                for skill in skills_raw.split(',')
                if skill.strip()
            ]

            try:
                student = Applicant(
                    user=None,
                    name=name,
                    email=email,
                    phone=phone,
                    role='APPLICANT',
                    qualification=qualification,
                    degree=degree,
                    college=college,
                    student_id=student_id,
                    department=department,
                    graduation_year=graduation_year,
                    cgpa=cgpa,
                    backlogs=backlogs,
                    skills=skills,
                )

                student.full_clean()
                student.save()

                messages.success(
                    request,
                    f"Student record for {name} was created successfully.",
                )

                return redirect('consultant_students')

            except ValidationError as exc:
                for field_errors in exc.message_dict.values():
                    for error in field_errors:
                        messages.error(request, error)

            except Exception as exc:
                messages.error(
                    request,
                    f"Unable to save student: {exc}"
                )

    return render(
        request,
        'recruitment/consultant/add_student.html',
        {
            'portal': 'consultant',
            'colleges': colleges,
            'form_data': form_data,
        },
    )


@consultant_required
def consultant_student_detail(request, applicant_id):
    consultant = request.user.consultant_profile

    student = get_object_or_404(
        Applicant.objects.select_related('college'),
        applicant_id=applicant_id,
        college__consultant=consultant,
    )

    applications = (
        Application.objects
        .filter(applicant=student)
        .select_related('job', 'job__category')
        .order_by('-applied_at')
    )

    return render(
        request,
        'recruitment/consultant/student_detail.html',
        {
            'portal': 'consultant',
            'student': student,
            'applications': applications,
        },
    )


@consultant_required
def consultant_edit_student(request, applicant_id):
    consultant = request.user.consultant_profile

    student = get_object_or_404(
        Applicant,
        applicant_id=applicant_id,
        college__consultant=consultant,
    )

    colleges = College.objects.filter(
        consultant=consultant,
    ).order_by('college_name')

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip().lower()
        phone = request.POST.get('phone', '').strip()
        qualification = request.POST.get('qualification', '').strip()
        degree = request.POST.get('degree', '').strip()
        student_id = request.POST.get('student_id', '').strip()
        department = request.POST.get('department', '').strip()
        skills_raw = request.POST.get('skills', '').strip()
        college_id = request.POST.get('college', '').strip()

        graduation_year, cgpa, backlogs, academic_error = (
            parse_student_academic_data(request)
        )

        college = None

        if college_id:
            college = get_object_or_404(
                College,
                id=college_id,
                consultant=consultant,
            )

        duplicate_email = Applicant.objects.filter(
            email__iexact=email,
        ).exclude(
            applicant_id=student.applicant_id,
        ).exists()

        if not all([name, email, phone, qualification, college]):
            messages.error(
                request,
                "Name, email, phone, qualification and college are required.",
            )

        elif duplicate_email:
            messages.error(
                request,
                "Another student record already uses this email.",
            )

        elif academic_error:
            messages.error(request, academic_error)

        else:
            student.name = name
            student.email = email
            student.phone = phone
            student.qualification = qualification
            student.degree = degree
            student.student_id = student_id
            student.department = department
            student.college = college
            student.graduation_year = graduation_year
            student.cgpa = cgpa
            student.backlogs = backlogs
            student.skills = [
                skill.strip()
                for skill in skills_raw.split(',')
                if skill.strip()
            ]

            try:
                student.full_clean()
                student.save()

                messages.success(
                    request,
                    f"{student.name}'s record was updated successfully.",
                )
                return redirect(
                    'consultant_student_detail',
                    applicant_id=student.applicant_id,
                )

            except ValidationError as exc:
                for field_errors in exc.message_dict.values():
                    for error in field_errors:
                        messages.error(request, error)

    return render(
        request,
        'recruitment/consultant/edit_student.html',
        {
            'portal': 'consultant',
            'student': student,
            'colleges': colleges,
        },
    )


@consultant_required
def consultant_delete_student(request, applicant_id):
    consultant = request.user.consultant_profile

    student = get_object_or_404(
        Applicant,
        applicant_id=applicant_id,
        college__consultant=consultant,
    )

    if request.method != 'POST':
        return redirect(
            'consultant_student_detail',
            applicant_id=student.applicant_id,
        )

    # Preserve application history. Deleting an applicant with applications
    # could destroy recruitment records through cascading deletion.
    if Application.objects.filter(applicant=student).exists():
        messages.error(
            request,
            "This student has application history and cannot be deleted. "
            "Keep the record to preserve recruitment history.",
        )
        return redirect(
            'consultant_student_detail',
            applicant_id=student.applicant_id,
        )

    student_name = student.name
    student.delete()

    messages.success(
        request,
        f"Student record for {student_name} was deleted.",
    )
    return redirect('consultant_students')



# ============================================================
# DEMO JOB BOARD
# ============================================================

def demo_job_board(request):
    """Built-in clean job board webpage for reliable live scraping demos."""

    date_one = (
        date.today() + timedelta(days=22)
    ).isoformat()

    date_two = (
        date.today() + timedelta(days=28)
    ).isoformat()

    date_three = (
        date.today() + timedelta(days=30)
    ).isoformat()

    demo_listings = [
        {
            'title': 'Full Stack Django Engineer',
            'company': 'CloudPulse Technologies',
            'category': 'Software Engineering',
            'qual': 'Python, Django, JavaScript, REST APIs',
            'desc': (
                'Develop dual-portal enterprise web apps '
                'and REST microservices.'
            ),
            'deadline': date_one,
        },
        {
            'title': 'Business Intelligence Analyst',
            'company': 'MetricWave Corp',
            'category': 'Data Science',
            'qual': 'SQL, Excel, Power BI, Python Pandas',
            'desc': (
                'Create executive dashboards and automated '
                'weekly KPI pipelines.'
            ),
            'deadline': date_two,
        },
        {
            'title': 'Product UI Designer',
            'company': 'StudioNova Digital',
            'category': 'Design & Frontend',
            'qual': 'Figma, CSS3 Animations, Design Systems',
            'desc': (
                'Design modern light/dark web experiences '
                'and interactive prototypes.'
            ),
            'deadline': date_three,
        },
    ]

    return render(
        request,
        'recruitment/demo_job_board.html',
        {'demo_listings': demo_listings},
    )


# ============================================================
# ADMIN INTERVIEW SCHEDULING
# ============================================================

@admin_required
def admin_schedule(request):
    if request.method == 'POST':
        category_id = request.POST.get('category_id')
        start_raw = request.POST.get('start_time')
        end_raw = request.POST.get('end_time')
        capacity_raw = request.POST.get('capacity', '10')

        try:
            category = get_object_or_404(
                JobCategory,
                category_id=category_id,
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
                "Please enter valid start time, end time, and capacity.",
            )
            return redirect('admin_schedule')

        if end_dt <= start_dt:
            messages.error(
                request,
                "End time must be strictly after start time.",
            )
            return redirect('admin_schedule')

        if slot_contains_sunday(start_dt, end_dt):
            messages.error(
                request,
                "Sunday is a non-working day. "
                "Interview slots cannot be created on Sundays "
                "or span across Sunday.",
            )
            return redirect('admin_schedule')

        if capacity < 1:
            messages.error(
                request,
                "Capacity must be at least 1.",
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
            f"Created interview slot for {category.category_name} "
            f"(Capacity: {capacity}).",
        )

        return redirect('admin_schedule')

    all_slots = (
        InterviewSlot.objects
        .select_related('category')
        .order_by('start_time')
    )

    slots = [
        slot for slot in all_slots
        if not slot_contains_sunday(
            slot.start_time,
            slot.end_time,
        )
    ]

    categories = JobCategory.objects.order_by('category_name')

    scheduled_interviews = (
        Interview.objects
        .select_related(
            'application__applicant',
            'application__job',
            'slot__category',
        )
        .order_by('-scheduled_at')
    )

    pending_apps_count = Application.objects.filter(
        application_status='APPLIED',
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
        },
    )


@admin_required
def admin_auto_schedule(request):
    if request.method == 'POST':
        category_id = request.POST.get('category_id') or None

        result = run_auto_schedule_all(
            category_id=category_id,
        )

        messages.success(
            request,
            f"Auto-Schedule complete! {result['scheduled']} "
            f"interview(s) scheduled & emailed "
            f"({result['skipped_one_chance']} skipped: already had 1 chance, "
            f"{result['skipped_no_slot']} skipped: no open slot for their category).",
        )

    return redirect('admin_schedule')


@admin_required
def admin_delete_slot(request, slot_id):
    if request.method == 'POST':
        slot = get_object_or_404(
            InterviewSlot,
            slot_id=slot_id,
        )

        if slot.booked_count > 0:
            messages.error(
                request,
                "Cannot delete a slot that already has scheduled interviews.",
            )
        else:
            slot.delete()
            messages.info(request, "Interview slot removed.")

    return redirect('admin_schedule')


# ============================================================
# ADMIN APPLICANTS AND NOTIFICATIONS
# ============================================================

@admin_required
def admin_applicants(request):
    status_filter = request.GET.get('status', 'ALL')

    apps = (
        Application.objects
        .select_related(
            'applicant',
            'job',
            'job__category',
            'interview',
            'interview__slot',
        )
        .prefetch_related('notifications')
        .order_by('-applied_at')
    )

    if status_filter in (
        'APPLIED',
        'SHORTLISTED',
        'SELECTED',
        'REJECTED',
        'WITHDRAWN',
    ):
        apps = apps.filter(
            application_status=status_filter,
        )

    applicant_rows = []

    for app in apps:
        interview = getattr(app, 'interview', None)
        latest_notif = app.notifications.order_by(
            '-sent_at'
        ).first()

        parsed_data = app.applicant.parsed_resume_data or {}
        skills = parsed_data.get("skills", [])

        if isinstance(skills, str):
            skills = [
                skill.strip()
                for skill in skills.replace("\n", ",").split(",")
                if skill.strip()
            ]

        parsed_data["skills"] = skills

        applicant_rows.append({
            'app': app,
            'interview': interview,
            'latest_notif': latest_notif,
        })

    notifications = (
        Notification.objects
        .select_related(
            'applicant',
            'application__job',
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
        },
    )


@admin_required
def admin_download_resume(request, applicant_id):
    """Securely download an applicant's resume."""

    applicant = get_object_or_404(
        Applicant,
        applicant_id=applicant_id,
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
            legacy_path = (base_dir / resume.name).resolve()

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

    response = FileResponse(
    file_obj,
    as_attachment=True,
    filename=filename,
    content_type='application/octet-stream',
)

    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store, max-age=0"
    response["Pragma"] = "no-cache"

    return response


@admin_required
def admin_update_decision(request, app_id):
    if request.method == 'POST':
        app = get_object_or_404(
            Application.objects.select_related(
                'applicant',
                'job',
            ),
            application_id=app_id,
        )

        decision = request.POST.get('decision')

        if decision not in ('SELECTED', 'REJECTED'):
            messages.error(request, "Invalid decision.")
            return redirect('admin_applicants')

        app.application_status = decision
        app.save(
            update_fields=[
                'application_status',
                'status_updated_at',
            ]
        )

        interview = getattr(app, 'interview', None)

        if interview and interview.interview_status == 'SCHEDULED':
            interview.interview_status = 'COMPLETED'
            interview.save(
                update_fields=['interview_status'],
            )

        send_decision_email(app, decision)

        messages.success(
            request,
            f"{app.applicant.name} marked as {decision} "
            f"for {app.job.job_title}. Automated email dispatched!",
        )

    return redirect('admin_applicants')


@admin_required
def admin_retry_email(request, notif_id):
    if request.method == 'POST':
        notif = get_object_or_404(
            Notification.objects.select_related(
                'applicant',
                'application__job',
            ),
            notification_id=notif_id,
        )

        retry_failed_notification(notif)

        messages.info(
            request,
            f"Retrying email delivery to {notif.applicant.email} "
            f"(Attempt #{notif.retry_count})...",
        )

    return redirect('admin_applicants')


@consultant_required
def consultant_import_students(request):
    consultant = request.user.consultant_profile

    colleges = College.objects.filter(
        consultant=consultant
    ).order_by('college_name')

    if request.method == 'POST':
        college_id = request.POST.get('college', '').strip()
        uploaded_file = request.FILES.get('student_file')
        source_url = request.POST.get('source_url', '').strip()

        if not college_id:
            messages.error(request, 'Please select a college.')
            return redirect('consultant_import_students')

        college = get_object_or_404(
            College,
            id=college_id,
            consultant=consultant
        )

        if bool(uploaded_file) == bool(source_url):
            messages.error(
                request,
                'Upload one file or provide one webpage URL, not both.'
            )
            return redirect('consultant_import_students')

        if uploaded_file:
            extension = uploaded_file.name.lower().rsplit(
                '.', 1
            )[-1]

            file_type_map = {
                'csv': 'CSV',
                'xlsx': 'EXCEL',
                'pdf': 'PDF',
                'docx': 'DOCX',
            }

            file_type = file_type_map.get(extension)

            if not file_type:
                messages.error(
                    request,
                    'Supported formats: CSV, XLSX, PDF and DOCX.'
                )
                return redirect('consultant_import_students')

            if uploaded_file.size > 5 * 1024 * 1024:
                messages.error(
                    request,
                    'File size must not exceed 5 MB.'
                )
                return redirect('consultant_import_students')

            source_name = uploaded_file.name

            try:
                raw_rows = extract_student_records(
                    file_type,
                    file_obj=uploaded_file
                )
            except Exception as exc:
                messages.error(
                    request,
                    f'Could not extract student records: {exc}'
                )
                return redirect('consultant_import_students')

        else:
            file_type = 'URL'
            source_name = source_url

            try:
                raw_rows = extract_student_records(
                    'URL',
                    url=source_url
                )
            except Exception as exc:
                messages.error(
                    request,
                    f'Could not extract webpage records: {exc}'
                )
                return redirect('consultant_import_students')

        if not raw_rows:
            messages.error(request, 'No student records found.')
            return redirect('consultant_import_students')

        if len(raw_rows) > 500:
            messages.error(
                request,
                'Maximum 500 student records per import.'
            )
            return redirect('consultant_import_students')

        normalized_rows = []

        for row_number, raw in enumerate(raw_rows, start=2):
            row = {
                str(key).strip().lower(): (
                    str(value).strip()
                    if value is not None else ''
                )
                for key, value in raw.items()
                if key is not None
            }

            name = row.get('name', '')
            email = row.get('email', '').lower()
            phone = row.get('phone', '')
            qualification = row.get('qualification', '')
            degree = row.get('degree', '')
            student_id = row.get('student_id', '')
            department = row.get('department', '')
            skills = row.get('skills', '')

            errors = []

            if not name:
                errors.append('Name is required.')

            if not email or not re.fullmatch(
                r'[^@\s]+@[^@\s]+\.[^@\s]+',
                email
            ):
                errors.append('Valid email is required.')

            if not phone:
                errors.append('Phone is required.')

            if not qualification:
                errors.append('Qualification is required.')

            graduation_year = None
            cgpa = None
            backlogs = None

            try:
                value = row.get('graduation_year', '')
                if value:
                    graduation_year = int(float(value))
                    if not 1900 <= graduation_year <= 2100:
                        raise ValueError
            except (ValueError, TypeError):
                errors.append('Invalid graduation year.')

            try:
                value = row.get('cgpa', '')
                if value:
                    cgpa = Decimal(value)
                    if not Decimal('0') <= cgpa <= Decimal('10'):
                        raise ValueError
            except (InvalidOperation, ValueError, TypeError):
                errors.append('CGPA must be between 0 and 10.')

            try:
                value = row.get('backlogs', '')
                if value:
                    backlogs = int(float(value))
                    if backlogs < 0:
                        raise ValueError
            except (ValueError, TypeError):
                errors.append(
                    'Backlogs must be a non-negative integer.'
                )

            if email and Applicant.objects.filter(
                email__iexact=email
            ).exists():
                errors.append(
                    'Email already exists in the system.'
                )

            normalized_rows.append({
                'row_number': row_number,
                'name': name,
                'email': email,
                'phone': phone,
                'qualification': qualification,
                'degree': degree,
                'student_id': student_id,
                'department': department,
                'graduation_year': graduation_year,
                'cgpa': str(cgpa) if cgpa is not None else '',
                'backlogs': backlogs,
                'skills': skills,
                'errors': errors,
            })

        # Detect duplicate email addresses inside this upload.
        seen_emails = set()

        for row in normalized_rows:
            email = row['email']

            if email and email in seen_emails:
                row['errors'].append(
                    'Duplicate email within uploaded file.'
                )

            if email:
                seen_emails.add(email)

        batch = StudentImportBatch.objects.create(
            consultant=consultant,
            college=college,
            source_name=source_name,
            source_file=uploaded_file if uploaded_file else None,
            source_url=source_url if not uploaded_file else None,
            file_type=file_type,
            records_imported=0,
            duplicates_skipped=0,
            failed_records=0,
            import_status='PREVIEW_PENDING',
        )

        request.session['student_import_preview'] = {
            'batch_id': batch.id,
            'consultant_id': consultant.id,
            'college_id': college.id,
            'rows': normalized_rows,
        }

        request.session.modified = True

        return redirect('consultant_import_confirm')

    return render(
        request,
        'recruitment/consultant/import_students.html',
        {
            'portal': 'consultant',
            'colleges': colleges,
        },
    )

@consultant_required
def consultant_import_confirm(request):
    consultant = request.user.consultant_profile

    preview = request.session.get('student_import_preview')

    if not preview:
        messages.error(request, 'No pending import preview found.')
        return redirect('consultant_import_students')

    if preview.get('consultant_id') != consultant.id:
        messages.error(request, 'Invalid import session.')
        return redirect('consultant_import_students')

    batch = get_object_or_404(
        StudentImportBatch,
        id=preview['batch_id'],
        consultant=consultant,
        college_id=preview['college_id'],
        import_status='PREVIEW_PENDING'
    )

    rows = preview['rows']

    if request.method == 'POST':
        selected_rows = set(
            request.POST.getlist('selected_rows')
        )

        successful = 0
        skipped = 0
        failed = 0

        for index, row in enumerate(rows):
            if str(index) not in selected_rows:
                skipped += 1
                continue

            # Read edited values from the preview form.
            for field in [
                'name', 'email', 'phone', 'qualification',
                'degree', 'student_id', 'department',
                'graduation_year', 'cgpa', 'backlogs', 'skills'
            ]:
                value = request.POST.get(
                    f'row_{index}_{field}', ''
                ).strip()

                row[field] = value

            row['email'] = row['email'].lower()

            errors = []

            if not row['name']:
                errors.append('Name is required.')

            if not re.fullmatch(
                r'[^@\s]+@[^@\s]+\.[^@\s]+',
                row['email']
            ):
                errors.append('Valid email is required.')

            if not row['phone']:
                errors.append('Phone is required.')

            if not row['qualification']:
                errors.append('Qualification is required.')

            graduation_year = None
            cgpa = None
            backlogs = 0

            try:
                if row['graduation_year']:
                    graduation_year = int(
                        float(row['graduation_year'])
                    )

                    if not 1900 <= graduation_year <= 2100:
                        raise ValueError
            except (ValueError, TypeError):
                errors.append('Invalid graduation year.')

            try:
                if row['cgpa']:
                    cgpa = Decimal(row['cgpa'])

                    if not Decimal('0') <= cgpa <= Decimal('10'):
                        raise ValueError
            except (InvalidOperation, ValueError, TypeError):
                errors.append('CGPA must be between 0 and 10.')

            try:
                if row['backlogs']:
                    backlogs = int(float(row['backlogs']))

                    if backlogs < 0:
                        raise ValueError
            except (ValueError, TypeError):
                errors.append(
                    'Backlogs must be a non-negative integer.'
                )

            if Applicant.objects.filter(
                email__iexact=row['email']
            ).exists():
                errors.append('Email already exists in the system.')

            if errors:
                row['errors'] = errors
                failed += 1
                continue

            try:
                skills = [
                    item.strip()
                    for item in row['skills'].split(',')
                    if item.strip()
                ]

                Applicant.objects.create(
                    user=None,
                    name=row['name'],
                    email=row['email'],
                    phone=row['phone'],
                    role='APPLICANT',
                    qualification=row['qualification'],
                    degree=row['degree'],
                    college=batch.college,
                    student_id=row['student_id'],
                    department=row['department'],
                    graduation_year=graduation_year,
                    cgpa=cgpa,
                    backlogs=backlogs,
                    skills=skills,
                )

                successful += 1

            except Exception:
                failed += 1

        batch.records_imported = successful
        batch.duplicates_skipped = skipped
        batch.failed_records = failed
        batch.import_status = 'COMPLETED'

        batch.save(update_fields=[
            'records_imported',
            'duplicates_skipped',
            'failed_records',
            'import_status',
        ])

        request.session.pop('student_import_preview', None)

        messages.success(
            request,
            f'Import completed. Added: {successful}, '
            f'Skipped: {skipped}, Failed: {failed}.'
        )

        return redirect('consultant_students')

    return render(
        request,
        'recruitment/consultant/import_preview.html',
        {
            'portal': 'consultant',
            'batch': batch,
            'rows': rows,
        },
    )

def check_consultant_student_eligibility(student, criteria):
    """
    Returns (eligible, reasons).

    Empty eligibility lists mean that no restriction is configured
    for that particular field.
    """

    reasons = []

    if not student.resume_path:
        reasons.append("Resume missing.")

    if criteria.minimum_cgpa is not None:
        if student.cgpa is None:
            reasons.append("CGPA missing; manual review required.")
        elif student.cgpa < criteria.minimum_cgpa:
            reasons.append("CGPA below minimum requirement.")

    if criteria.maximum_backlogs is not None:
        if student.backlogs is None:
            reasons.append("Backlog information missing.")
        elif student.backlogs > criteria.maximum_backlogs:
            reasons.append("Backlogs exceed the permitted limit.")

    if criteria.eligible_departments:
        if not student.department:
            reasons.append("Department missing.")
        elif student.department.strip().casefold() not in [
            value.strip().casefold()
            for value in criteria.eligible_departments
        ]:
            reasons.append("Department not eligible.")

    if criteria.eligible_degrees:
        if not student.degree:
            reasons.append("Degree information missing.")
        elif student.degree.strip().casefold() not in [
            value.strip().casefold()
            for value in criteria.eligible_degrees
        ]:
            reasons.append("Degree not eligible.")

    if criteria.eligible_graduation_years:
        if student.graduation_year is None:
            reasons.append("Graduation year missing.")
        elif student.graduation_year not in criteria.eligible_graduation_years:
            reasons.append("Graduation year not eligible.")

    if criteria.required_skills:
        student_skills = {
            skill.strip().casefold()
            for skill in (student.skills or [])
        }

        missing_skills = [
            skill for skill in criteria.required_skills
            if skill.strip().casefold() not in student_skills
        ]

        if missing_skills:
            reasons.append(
                "Missing required skills: " + ", ".join(missing_skills)
            )

    return not reasons, reasons


@consultant_required
def consultant_bulk_apply(request):
    consultant = request.user.consultant_profile

    colleges = College.objects.filter(
        consultant=consultant
    ).order_by('college_name')

    students = Applicant.objects.filter(
        college__consultant=consultant
    ).select_related('college').order_by('name')

    jobs = JobPosting.objects.filter(
        status='OPEN',
        application_deadline__gte=timezone.localdate()
    ).order_by('application_deadline')

    if request.method == 'POST':
        job_id = request.POST.get('job_id', '').strip()
        college_id = request.POST.get('college_id', '').strip()
        selected_ids = request.POST.getlist('students')

        if not job_id or not selected_ids:
            messages.error(
                request,
                'Select a job and at least one student.'
            )
            return redirect('consultant_bulk_apply')

        job = get_object_or_404(
            JobPosting,
            job_id=job_id,
            status='OPEN',
            application_deadline__gte=timezone.localdate()
        )

        if college_id:
            if not college_id.isdigit():
                messages.error(request, 'Invalid college selection.')
                return redirect('consultant_bulk_apply')

            selected_college = get_object_or_404(
                College,
                id=int(college_id),
                consultant=consultant
            )
            students = students.filter(college=selected_college)

        students = students.filter(
            applicant_id__in=selected_ids
        ).distinct()

        if students.count() != len(set(selected_ids)):
            messages.error(
                request,
                'Some selected students are invalid or do not belong to your organization.'
            )
            return redirect('consultant_bulk_apply')

        try:
            criteria = job.eligibility_criteria
        except JobEligibilityCriteria.DoesNotExist:
            messages.error(
                request,
                'This job has no configured eligibility criteria. '
                'Bulk applications are disabled until the criteria are configured.'
            )
            return redirect('consultant_bulk_apply')

        preview_rows = []
        eligible_ids = []

        for student in students:
            reasons = []

            consent = StudentConsent.objects.filter(
                applicant=student,
                consultant=consultant,
                status='GRANTED'
            ).first()

            if not consent:
                reasons.append('Student consent not granted.')

            already_applied = Application.objects.filter(
                applicant=student,
                job=job
            ).exists()

            if already_applied:
                reasons.append('Already applied for this job.')

            academically_eligible, academic_reasons = (
                check_consultant_student_eligibility(student, criteria)
            )

            reasons.extend(academic_reasons)

            eligible = not reasons

            if eligible:
                eligible_ids.append(student.applicant_id)

            preview_rows.append({
                'id': student.applicant_id,
                'name': student.name,
                'email': student.email,
                'college': student.college.college_name,
                'eligible': eligible,
                'reasons': reasons,
            })

        request.session['consultant_bulk_preview'] = {
            'consultant_id': consultant.id,
            'job_id': job.job_id,
            'eligible_ids': eligible_ids,
            'rows': preview_rows,
        }

        request.session.modified = True

        return redirect('consultant_bulk_apply_confirm')

    return render(
        request,
        'recruitment/consultant/bulk_apply.html',
        {
            'portal': 'consultant',
            'colleges': colleges,
            'students': students,
            'jobs': jobs,
        }
    )


@consultant_required
def consultant_bulk_apply_confirm(request):
    consultant = request.user.consultant_profile

    preview = request.session.get('consultant_bulk_preview')

    if not preview or preview.get('consultant_id') != consultant.id:
        messages.error(request, 'No valid bulk application preview found.')
        return redirect('consultant_bulk_apply')

    job = get_object_or_404(
        JobPosting,
        job_id=preview['job_id'],
        status='OPEN',
        application_deadline__gte=timezone.localdate()
    )

    if request.method == 'POST':
        eligible_ids = preview['eligible_ids']

        batch = BulkApplicationBatch.objects.create(
            consultant=consultant,
            job=job,
            total_students=len(preview['rows']),
            successful=0,
            skipped=0,
            failed=0,
            status='PROCESSING',
        )

        successful = 0
        skipped = 0
        failed = 0

        for applicant_id in eligible_ids:
            try:
                with transaction.atomic():
                    student = Applicant.objects.get(
                        applicant_id=applicant_id,
                        college__consultant=consultant
                    )

                    # Recheck consent immediately before submission.
                    has_consent = StudentConsent.objects.filter(
                        applicant=student,
                        consultant=consultant,
                        status='GRANTED'
                    ).exists()

                    if not has_consent or not student.resume_path:
                        skipped += 1
                        continue

                    Application.objects.create(
                        applicant=student,
                        job=job,
                        application_status='APPLIED',
                        submitted_by_consultant=consultant,
                        submission_source='CONSULTANT',
                        bulk_batch=batch,
                    )

                    successful += 1

            except Application.DoesNotExist:
                skipped += 1

            except IntegrityError:
                # Duplicate applicant/job application.
                skipped += 1

            except Exception:
                failed += 1

        batch.successful = successful
        batch.skipped = skipped
        batch.failed = failed

        if failed:
            batch.status = 'PARTIAL' if successful or skipped else 'FAILED'
        else:
            batch.status = 'COMPLETED'

        batch.completed_at = timezone.now()
        batch.save(update_fields=[
            'successful',
            'skipped',
            'failed',
            'status',
            'completed_at',
        ])

        request.session.pop('consultant_bulk_preview', None)

        messages.success(
            request,
            f'Bulk application completed. '
            f'Successful: {successful}, '
            f'Skipped: {skipped}, '
            f'Failed: {failed}.'
        )

        return redirect('consultant_students')

    return render(
        request,
        'recruitment/consultant/bulk_apply_confirm.html',
        {
            'portal': 'consultant',
            'job': job,
            'rows': preview['rows'],
            'eligible_count': len(preview['eligible_ids']),
            'excluded_count': len(preview['rows']) - len(preview['eligible_ids']),
        }
    )

def _photon_search(params):
    """Query the Photon geocoder, which indexes OpenStreetMap data."""
    response = requests.get(
        'https://photon.komoot.io/api/',
        params=params,
        headers={'User-Agent': 'SmartCruit/1.0 (recruitment college search)'},
        timeout=8,
    )
    response.raise_for_status()
    return response.json()


@consultant_required
def search_cities(request):
    """Worldwide city autocomplete using the OpenStreetMap-based Photon API."""
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'cities': []})

    try:
        data = _photon_search({'q': query, 'layer': 'city', 'limit': 8, 'lang': 'en'})
    except requests.RequestException as exc:
        logging.getLogger(__name__).warning('Photon city search failed: %s', exc)
        return JsonResponse({'error': 'Worldwide city search is temporarily unavailable.'}, status=502)

    cities = []
    for feature in data.get('features', []):
        props = feature.get('properties', {})
        coords = feature.get('geometry', {}).get('coordinates', [])
        if len(coords) < 2 or not props.get('name'):
            continue
        label_parts = [props.get('name'), props.get('state'), props.get('country')]
        label = ', '.join(dict.fromkeys(part for part in label_parts if part))
        cities.append({
            'id': f"{props.get('osm_type', '')}:{props.get('osm_id', '')}",
            'label': label,
            'lat': coords[1],
            'lon': coords[0],
        })
    return JsonResponse({'cities': cities})


@consultant_required
def get_colleges_by_city(request, city_id):
    """Search education-related places near the selected city worldwide."""
    query = request.GET.get('q', '').strip()
    city_name = request.GET.get('city', '').strip()
    try:
        latitude = float(request.GET.get('lat', ''))
        longitude = float(request.GET.get('lon', ''))
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError
    except (TypeError, ValueError):
        return JsonResponse({'colleges': [], 'error': 'Select a valid city first.'}, status=400)

    if len(query) < 2:
        return JsonResponse({'colleges': []})

    try:
        data = _photon_search({
            'q': f'{query} {city_name}',
            'lat': latitude,
            'lon': longitude,
            'zoom': 13,
            'limit': 12,
            'lang': 'en',
        })
    except requests.RequestException as exc:
        logging.getLogger(__name__).warning('Photon institution search failed: %s', exc)
        return JsonResponse({'error': 'Institution search is temporarily unavailable.'}, status=502)

    # Photon uses the selected coordinates as a ranking bias, not a strict
    # geographic boundary. Enforce the selected city using the locality fields
    # returned with each result so nearby towns are not mixed into the list.
    selected_city = city_name.split(',', 1)[0].strip().casefold()
    city_aliases = {selected_city}
    if selected_city in {'medinipur', 'midnapore'}:
        city_aliases.update({'medinipur', 'midnapore'})

    colleges = []
    seen = set()
    education_values = {'college', 'university', 'school', 'faculty', 'research_institute'}
    for feature in data.get('features', []):
        props = feature.get('properties', {})
        name = props.get('name', '').strip()
        osm_type = props.get('osm_type', '')
        osm_id = props.get('osm_id', '')
        osm_key = props.get('osm_key', '')
        osm_value = props.get('osm_value', '')

        # Do not treat the district as the city. For example, Panskura and
        # Midnapore are both in Purba/Paschim Medinipur district areas, but
        # they are different localities and must remain separate selections.
        result_city = (
            props.get('city') or props.get('town') or props.get('village')
            or props.get('municipality') or props.get('locality') or ''
        ).strip().casefold()
        if not result_city or result_city not in city_aliases:
            continue

        # Keep known education features. Some OSM institutions are tagged as
        # landuse=education or building=university rather than amenity=college.
        is_education = (
            (osm_key == 'amenity' and osm_value in education_values)
            or (osm_key == 'building' and osm_value in education_values)
            or (osm_key == 'landuse' and osm_value == 'education')
            or (osm_key == 'office' and osm_value == 'educational_institution')
        )
        if not name or not osm_type or not osm_id or not is_education:
            continue

        external_id = f'{osm_type}:{osm_id}'
        if external_id in seen:
            continue
        seen.add(external_id)

        address_parts = [
            props.get('street'), props.get('housenumber'), props.get('district'),
            props.get('city'), props.get('state'), props.get('country'),
        ]
        address = ', '.join(dict.fromkeys(part for part in address_parts if part))
        if not address:
            address = ', '.join(part for part in [city_name, props.get('country')] if part)

        colleges.append({
            'id': external_id,
            'college_name': name,
            'location': address,
        })

    return JsonResponse({'colleges': colleges})
    