import yfinance as yf

symbols = [
    "^NSEI",
    "^NSEBANK",
    "^INDIAVIX"
]

for s in symbols:

    print("\n", s)

    df = yf.download(
        s,
        period="5d",
        progress=False,
        auto_adjust=False
    )

    print(df.tail())
