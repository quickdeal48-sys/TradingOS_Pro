from pathlib import Path
import pandas as pd
import re

f="/mnt/e/ATUL+srn+book/Pasted text(255).txt"

lines=[
    x.strip()
    for x in Path(f).read_text(
        encoding="utf-8",
        errors="ignore"
    ).splitlines()
]

lines=[x for x in lines if x]

rows=[]
i=0

while i < len(lines)-6:

    if re.fullmatch(r"\d+", lines[i]):

        rows.append([
            int(lines[i]),   # rank
            lines[i+1],      # symbol
            lines[i+2],      # company_name
            lines[i+3],      # market_cap_text
            lines[i+4],      # price_text
            lines[i+5],      # change_pct
            lines[i+6]       # ev_text / revenue_text
        ])

        i += 7
    else:
        i += 1

df=pd.DataFrame(
    rows,
    columns=[
        "rank",
        "symbol",
        "company_name",
        "market_cap_text",
        "price_text",
        "change_pct",
        "ev_text"
    ]
)

print(df.head())
print("Rows:",len(df))

out="/mnt/e/Trading/marketcap_latest.csv"
df.to_csv(out,index=False)

print("Saved:",out)
