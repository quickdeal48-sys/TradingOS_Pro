from transformers import pipeline

pipe = pipeline(
    "text-classification",
    model="ProsusAI/finbert",
    device=0
)

headlines = [
    "TCS wins a ₹5000 crore AI contract",
    "Infosys cuts revenue guidance",
    "SEBI investigates company accounts"
]

for h in headlines:
    print(h)
    print(pipe(h))
    print("-" * 50)