#!/usr/bin/env python3

"""
TradingOS
Universal NSE Bhavcopy Loader

Supports:
    - CSV
    - ZIP
    - EQ Bhavcopy
    - SME Bhavcopy

Loads into:

    research.nse_bhavcopy_full

Logs imports into:

    research.import_history
"""

from pathlib import Path
import zipfile
import hashlib
import pandas as pd
import psycopg2
from io import BytesIO

# ---------------------------------------------------

ROOT = Path("/mnt/e/ATUL+srn+book")

DB = dict(
    host="localhost",
    port=5433,
    database="trading",
    user="postgres",
    password="YOUR_PASSWORD"
)

# ---------------------------------------------------

CSV_PATTERNS = [

    "sec_bhavdata_full",

    "sme"

]

# ---------------------------------------------------

def checksum(path):

    h = hashlib.md5()

    with open(path,"rb") as f:

        while True:

            b = f.read(8192)

            if not b:

                break

            h.update(b)

    return h.hexdigest()

# ---------------------------------------------------

def is_candidate(path):

    n = path.name.lower()

    return any(x in n for x in CSV_PATTERNS)

# ---------------------------------------------------

def all_files():

    for p in ROOT.rglob("*"):

        if p.suffix.lower() in (".csv",".zip"):

            if is_candidate(p):

                yield p

# ---------------------------------------------------

print("Scanning...")

for f in all_files():

    print(f)
