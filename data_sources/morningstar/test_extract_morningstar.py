import re

html = open("I_page.html", "r", encoding="utf-8").read()

isins = re.findall(r'INE[A-Z0-9]{9,}', html)

print("ISINs found:", len(isins))
print()

for i in isins[:20]:
    print(i)
