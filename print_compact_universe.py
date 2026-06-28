import pandas as pd

INPUT = "/mnt/c/Trading/Config/nse_clean_universe.csv"
OUTPUT = "/mnt/c/Trading/Config/nse_compact_print.txt"

df = pd.read_csv(INPUT)

symbols = sorted(df["trading_symbol"].tolist())

# =========================
# SETTINGS (TUNE THESE)
# =========================
cols_per_row = 8        # 🔥 6–8 best for printing
col_width = 14         # spacing per column

# =========================
# BUILD LINES
# =========================
lines = []

for i in range(0, len(symbols), cols_per_row):
    row = symbols[i:i + cols_per_row]
    line = "".join(s.ljust(col_width) for s in row)
    lines.append(line)

# =========================
# SAVE
# =========================
with open(OUTPUT, "w") as f:
    f.write("\n".join(lines))

print("✅ Compact print file created:")
print(OUTPUT)
