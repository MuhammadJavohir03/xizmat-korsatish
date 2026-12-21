import calendar
import datetime as dt


def add_months(day: dt.date, months: int) -> dt.date:
    """Sanaga oy qo'shadi; oy oxiridan oshsa oxirgi kunga tushadi (31.01 + 1 oy = 28/29.02)."""
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return day.replace(
        year=year, month=month, day=min(day.day, calendar.monthrange(year, month)[1])
    )
