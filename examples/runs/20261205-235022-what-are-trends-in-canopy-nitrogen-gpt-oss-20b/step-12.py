# Step 12 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-12.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import os
hf008_path = r'C:\crtusers\matei\prj\repos\hf-dataset-search\data\answer-cache\hf008'
print('hf008 folder exists:', os.path.isdir(hf008_path))
print('Contents of hf008:', os.listdir(hf008_path)[:20])
