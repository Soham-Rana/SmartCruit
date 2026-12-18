from django.db import transaction
from django.utils import timezone
from recruitment.models import Application, Interview, InterviewSlot
from recruitment.services.email_service import send_interview_scheduled_email
from recruitment.services.scheduling_rules import slot_contains_sunday

def run_auto_schedule_all(category_id=None):
    """
    First-Come, First-Served batch scheduler:
    - Enforces 1 interview chance per applicant per Job Category.
    - Matches each applicant strictly to an open InterviewSlot of the SAME JobCategory.
    - Respects slot capacity and triggers async Interview emails.
    """
    qs = (
        Application.objects
        .filter(application_status='APPLIED')
        .select_related('applicant', 'job', 'job__category')
        .order_by('applied_at')
    )
    if category_id:
        qs = qs.filter(job__category_id=category_id)

    already_interviewed_pairs = set(
        Interview.objects
        .exclude(interview_status='CANCELLED')
        .values_list('application__applicant_id', 'slot__category_id')
    )

    scheduled_count = 0
    skipped_one_chance = 0
    skipped_no_slot = 0
    to_email = []

    with transaction.atomic():
        for app in qs:
            # Rule 1: One applicant gets a chance ONCE per Job Category
            pair = (app.applicant_id, app.job.category_id)
            if pair in already_interviewed_pairs:
                skipped_one_chance += 1
                continue

            # Rule 2: Single JobCategory per InterviewSlot + available capacity
            
            open_slots = (
                InterviewSlot.objects
                .select_for_update()
                .filter(
                    category=app.job.category,
                    end_time__gte=timezone.now()
                )
                .order_by('start_time')
            )

            # Exclude Sundays and slots spanning Sunday.
            open_slots = [
                slot for slot in open_slots
                if not slot_contains_sunday(
                    slot.start_time,
                    slot.end_time
                )
            ]

            chosen_slot = next((s for s in open_slots if s.booked_count < s.capacity), None)

            if not chosen_slot:
                skipped_no_slot += 1
                continue

            Interview.objects.create(
                application=app,
                slot=chosen_slot,
                interview_status='SCHEDULED',
                scheduling_mode='AUTO_BATCH',
            )
            chosen_slot.booked_count += 1
            chosen_slot.save(update_fields=['booked_count'])

            app.application_status = 'SHORTLISTED'
            app.save(update_fields=['application_status', 'status_updated_at'])

            already_interviewed_pairs.add(pair)
            to_email.append((app, chosen_slot))
            scheduled_count += 1

    # Fire async emails after DB transaction commits cleanly
    for app, slot in to_email:
        send_interview_scheduled_email(app, slot)

    return {
        'scheduled': scheduled_count,
        'skipped_one_chance': skipped_one_chance,
        'skipped_no_slot': skipped_no_slot,
    }