from datetime import timedelta

from apps.squads.models import Holiday


def calculate_end_date(start_date, working_days, country=None):
    """
    Calculate the end date given a start date and a number of working days.

    - Weekends (Saturday, Sunday) are excluded.
    - If `country` is provided, holidays for that country are also excluded.
    - The start date itself counts as day 1 if it is a working day.
    """
    if not start_date or working_days is None or working_days < 1:
        return None

    # Pre-load holidays for the country
    holiday_dates = set()
    if country:
        holiday_dates = set(
            Holiday.objects.filter(country=country).values_list("date", flat=True)
        )

    days_remaining = working_days
    current_date = start_date
    end_date = None

    while days_remaining > 0:
        weekday = current_date.weekday()
        is_weekend = weekday >= 5  # Saturday=5, Sunday=6
        is_holiday = current_date in holiday_dates

        if not is_weekend and not is_holiday:
            days_remaining -= 1
            end_date = current_date

        current_date += timedelta(days=1)

    return end_date
