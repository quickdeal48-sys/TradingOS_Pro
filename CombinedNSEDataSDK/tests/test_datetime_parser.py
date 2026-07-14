from nsedatasdk.utils.datetime_parser import (
    parse_nse_date,
    parse_nse_datetime,
)


print(parse_nse_date("10-Jul-2026"))
print(parse_nse_datetime("10-Jul-2026 15:30"))
print(parse_nse_datetime("10-Jul-2026 17:00"))
print(parse_nse_date("2026-07-10"))
print(parse_nse_datetime("2026-07-10T15:30:00"))

print(parse_nse_date(""))
print(parse_nse_datetime(""))
print(parse_nse_date(None))
print(parse_nse_datetime(None))

