"""Answer agent: a question in, an answer out, from Harvard Forest data.

Claude searches the archive with the `hf_search` engine, reads dataset
descriptions, downloads the tables it needs, and analyzes them by writing short
Python scripts that run on this machine. Each run is saved under `runs/`: the
scripts, their printed output, the chart, and an `answer.md` that names the
datasets the answer rests on.

    python -m hf_analyst "How has soil temperature changed at Harvard Forest?"
    python -m hf_analyst.web                  the same, on a page in the browser

Where things are, in the order a run uses them:

    __main__.py  command line: one question, --batch, --rerun, --model a,b
    agent.py     ask(): makes the run folder and drives Claude's tool loop
    local.py     the same loop for a free model through Ollama
    prompt.py    the system prompt: how to work, rules for the answer
    tools.py     the six tools the model can call, and final_answer's checks
    trend.py     the standard trend-over-years script the trend tool runs
    fetch.py     downloads a data table from the archive, once, into a cache
    sandbox.py   saves and runs each model-written script, with a time limit
    report.py    writes answer.md and run.json; checks the answer's numbers
    web.py       the browser page's server (page itself: web/answer.html)
    config.py    settings, prices, and the ways a run can end
"""
