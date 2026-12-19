# MultiAgentBay

Multi-agent model cards for frontier models. Private demo, not published. Spec: [docs/SPEC.md](docs/SPEC.md).

The tooling is a small copy of [GlassBay](https://github.com/one-2/glassbay). Python 3, standard library only.

| Path | Content |
| --- | --- |
| `catalogs/spec.json` | Fields and kinds of the 5 catalogues: evals, environments, incidents, mitigations, taxonomies. |
| `catalogs/<catalog>/<id>.json` | One entry per file. |
| `suite/v0.json` | Eval suite v0: the rows of a model card. |
| `cards/<id>.json` | One model card per file. Each value has a status, source URL, location, n, spread and date read. |
| `scripts/build.py` | Validates every entry, the suite and the cards, and builds `_site/`. |
| `scripts/card_pages.py`, `cards.css` | Build the grid page `grid.html` and one card page `card-<id>.html` per model. |
| `scripts/local_server.py` | Read-only JSON server on 127.0.0.1. |
| `scripts/mcp_server.py` | Read-only MCP server over stdio. |

## Commands

```sh
python3 scripts/build.py
python3 -m unittest discover -s tests
python3 -m http.server --bind 127.0.0.1 --directory _site 8000
python3 scripts/local_server.py --port 8765
```

The news page (`news.html`) is a copy of [Multi-Agent News](https://www.stelliott.online/multiagent-news/). `python3 scripts/news.py sync` updates it; see `scripts/news.py`.

MCP client setup, run from the repository root after a build:

```json
{"mcpServers": {"multiagentbay": {"command": "python3", "args": ["scripts/mcp_server.py"]}}}
```
