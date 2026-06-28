from datetime import date

# NSE / BSE major holidays (sample 2026 — you can update yearly)
INDIAN_MARKET_HOLIDAYS = {
    date(2026, 1, 26),   # Republic Day
    date(2026, 3, 6),    # Holi
    date(2026, 3, 25),   # Ram Navami
    date(2026, 4, 14),   # Ambedkar Jayanti
    date(2026, 4, 18),   # Good Friday
    date(2026, 5, 1),    # Maharashtra Day
    date(2026, 8, 15),   # Independence Day
    date(2026, 10, 2),   # Gandhi Jayanti
    date(2026, 11, 12),  # Diwali (example)
    date(2026, 11, 25),  # Guru Nanak Jayanti
    date(2026, 12, 25),  # Christmas
}


def is_market_holiday(today):
    return today in INDIAN_MARKET_HOLIDAYS
