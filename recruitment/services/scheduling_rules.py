
from datetime import timedelta
from django.utils import timezone


def slot_contains_sunday(start_time, end_time):
    """
    Returns True if any calendar day touched by an
    interview slot is Sunday, using Django's local timezone.
    """
    start_date = timezone.localtime(start_time).date()
    end_date = timezone.localtime(end_time).date()

    current_date = start_date

    while current_date <= end_date:
        if current_date.weekday() == 6:
            return True

        current_date += timedelta(days=1)

    return False
