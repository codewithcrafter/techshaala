from datetime import datetime, date, time
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    """Return current timezone-aware datetime in Asia/Kolkata."""
    return datetime.now(IST)


def today_ist() -> date:
    """Return current date in Asia/Kolkata."""
    return now_ist().date()


def format_date_display(d: date | datetime | str) -> str:
    """Format date as DD-MM-YYYY."""
    if isinstance(d, str):
        # Accept YYYY-MM-DD or DD-MM-YYYY
        if len(d) >= 10 and d[4] == "-":
            parts = d[:10].split("-")
            return f"{parts[2]}-{parts[1]}-{parts[0]}"
        return d
    return d.strftime("%d-%m-%Y")


def format_date_iso(d: date | datetime) -> str:
    """Format date as YYYY-MM-DD for consistent internal storage."""
    return d.strftime("%Y-%m-%d")


def format_time_display(t: datetime | time | str) -> str:
    """Format time as HH:MM:SS AM/PM."""
    if isinstance(t, str):
        return t
    return t.strftime("%I:%M:%S %p")


def format_datetime_iso(dt: datetime) -> str:
    """Format datetime as ISO-8601 string."""
    return dt.isoformat(timespec="seconds")


def parse_time_12h_or_24h(time_str: str) -> time:
    """Parse time string in 'HH:MM AM/PM', 'HH:MM:SS AM/PM', or 'HH:MM' 24h format."""
    s = time_str.strip().upper()
    for fmt in ("%I:%M %p", "%I:%M:%S %p", "%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized time format: {time_str}")
