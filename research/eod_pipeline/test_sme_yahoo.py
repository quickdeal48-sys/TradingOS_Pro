import yfinance as yf

symbols = [
    "AAKAAR",
    "ABHAPOWER",
    "ACCPL",
    "AERON",
    "AMBAAUTO",
    "AMCL",
    "ARHAM",
    "BRACEPORT",
    "DHARIWAL",
    "PARAMATRIX",
]

for s in symbols:
    ticker = f"{s}-SM.NS"

    print(f"Testing {ticker} ...")

    df = yf.download(
        ticker,
        period="5d",
        auto_adjust=False,
        progress=False,
        threads=False,
    )

    if df.empty:
        print(f"EMPTY  : {ticker}")
    else:
        print(f"SUCCESS: {ticker} rows={len(df)}")
