# API ↔ CLI Map

The dashboard, the Python API and the CLI share one engine (`hydroswift/core/engine.py`): one catalog schema, one status model, one manifest.

| Step | Python | CLI | Dashboard |
| :--- | :--- | :--- | :--- |
| Find | `hs.search` | `hyswift search` | **Search** |
| Size | `hs.estimate` | `hyswift search --estimate` | **Options → Estimate size** |
| Get | `hs.fetch` | `hyswift get` | **Download** |
| Tidy view | `hs.load` | `hyswift show` | **Analysis** |
| Statistics | `hs.summary`, `hs.resample` | `hyswift stats` | **Analysis → Summary & data quality** |
| One file | `hs.merge` | `hyswift merge` | **Options → Format** |
| Figures | `hs.plot` | `hyswift plot` | **Analysis** |
| Map | `hs.map` | `hyswift map` | Map beside the results |
| Reservoirs | `hs.rsms` | `hyswift rsms` | **Reservoirs** |

Details: [Python API Guide](PYTHON_API_GUIDE.md), [CLI Usage Guide](CLI_USAGE_GUIDE.md), [Dashboard Guide](GUI_GUIDE.md).
