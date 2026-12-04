# Walkthrough notebooks

Four notebooks that go through the whole project, one piece at a time. Each one runs offline from a clone of this repository (`pip install -r requirements.txt`, then open it in Jupyter or VS Code). GitHub shows them with their outputs, so they can also be read without running anything.

| # | Notebook | What it covers |
|---|---|---|
| 1 | [Searching the Harvard Forest archive](01-harvard-forest-search.ipynb) | Dataset metadata, keyword search, search by meaning, hybrid ranking, what was measured |
| 2 | [All of EDI, and a test built from citations](02-edi-search-and-evaluation.ipynb) | 10,639 EDI packages, the comparison with EDI's own search, test queries taken from papers |
| 3 | [How the answer agent works](03-answer-agent.ipynb) | The prompt, the five tools, downloads, running scripts, checking numbers, a real run replayed |
| 4 | [Plotkin's three questions](04-plotkin-questions.ipynb) | The agent's answers, charts and steps for the three test questions, as produced |

A short clip of the answer page is in [reports/answer-agent-demo.gif](../reports/answer-agent-demo.gif).

Cells that would need Ollama (search by meaning on a new query) or the network (downloading a data table) say so and fall back to what ships in the repository. The answer agent's runs on the three questions are saved in [examples/](../examples/README.md), so notebooks 3 and 4 replay them without calling a model.
