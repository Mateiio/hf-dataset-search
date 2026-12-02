"""Answer agent: a question in, an answer out, from Harvard Forest data.

Claude searches the archive with the `hf_search` engine, reads dataset
descriptions, downloads the tables it needs, and analyzes them by writing short
Python scripts that run on this machine. Each run is saved under `runs/`: the
scripts, their printed output, the chart, and an `answer.md` that names the
datasets the answer rests on.

    python -m answer "How has soil temperature changed at Harvard Forest?"
"""
