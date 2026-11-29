# HydroSwift Installation

## Local pip installation

Clone the repository and install HydroSwift into your current Python environment:

```bash
git clone https://github.com/carbform/HydroSwift.git
cd HydroSwift
python -m pip install --upgrade pip
python -m pip install -e .
```

The web dashboard needs the `gui` extra:

```bash
python -m pip install -e ".[gui]"
```

For everything (dashboard, geospatial and terminal extras):

```bash
python -m pip install -e ".[all]"
```

Python 3.9 or newer is required. `hyswift rsms backfill` also needs the `pdftotext` program.

### Verify the install

```bash
python -m hydroswift --help
hyswift --version
```

## For Linux users

An installer for Linux is included at `scripts/install.sh`.

Run it with:

```bash
bash scripts/install.sh
```
