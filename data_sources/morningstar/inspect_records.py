import re

html = open("I_page.html", "r", encoding="utf-8").read()

isins = re.finditer(r'INE[A-Z0-9]{9,}', html)

for m in isins:
    start = max(0, m.start() - 250)
    end = min(len(html), m.end() + 250)

    print("\n" + "="*80)
    print(html[start:end])
    print("="*80)
    break
