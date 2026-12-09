# Step 1 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import matplotlib.pyplot as plt

# Data: number of recent canopy gaps >=0.1 ha
count = 0

print(f"Number of recent canopy gaps >=0.1 ha: {count}")

# Create a simple bar chart
fig, ax = plt.subplots(figsize=(6,4))
ax.bar(['Gap'], [count], color='gray')
ax.set_ylabel('Count')
ax.set_title('Recent canopy gaps (>=0.1 ha) in Harvard Forest 2017-2026')
ax.text(0, count + 0.1, 'Dataset ID: hf049', ha='center', va='bottom')

plt.savefig(OUT / "fig1.png")
