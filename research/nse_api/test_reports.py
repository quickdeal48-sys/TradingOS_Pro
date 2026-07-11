import json

from archives import NSEArchives

nse = NSEArchives()

archives = json.dumps([
    {
        "name": "F&O - Bhavcopy(csv)",
        "type": "archives",
        "category": "derivatives",
        "section": "equity"
    }
])

data = nse.reports(
    archives=archives,
    date="02-Jul-2026"
)

print(type(data))
print(data.keys())
print(data)

