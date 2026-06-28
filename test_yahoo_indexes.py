import yfinance as yf

symbols = [

    "^NSEI",
    "^NSEBANK",
    "^INDIAVIX",

    "^CNXIT",
    "^CNXAUTO",
    "^CNXPHARMA",
    "^CNXFMCG",
    "^CNXMETAL",
    "^CNXREALTY",

    "^CRSLDX",
    "^CNX500",
    "^CNX100",
    "^CNX200"
]

for s in symbols:

    print("\n====================")
    print("TESTING:", s)

    try:

        df = yf.download(
            s,
            period="5d",
            progress=False,
            auto_adjust=False
        )

        if df.empty:
            print("NO DATA")
        else:
            print("ROWS:", len(df))
            print(df.tail(1))

    except Exception as e:
        print("ERROR:", e)
