"""Qt-free logic behind the GUI workbench, so it can be tested without a display."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable, List, Optional

import pandas as pd

from hydroswift.core.boundaries import INDIAN_BASINS, INDIAN_STATES

# Columns shown in the Review table, in order: (catalog column, header)
REVIEW_COLUMNS = [
    ("Source", "Source"), ("Title", "Title / station"), ("Place", "Location"),
    ("Variable", "Variable"), ("Resolution", "Resolution"), ("Coverage", "Coverage"),
    ("Provider", "Provider"), ("MatchedOn", "Matched on"), ("Inferred", "Not stated by source"),
    ("EstRecords", "Est. records"),
]

# the order sources are searched, listed and shown in the dashboard
SOURCE_ORDER = ("NWDP", "WRIS", "CWC")


def _plain(text) -> str:
    return " ".join(str(text).replace("_", " ").replace("&", " and ").split()).lower()


def _named(text: str, names) -> List[str]:
    """Which of *names* occur as whole words in *text*.

    Longest first, each match taken out, so "Tapi to Tadri" is not also read as "Tapi".
    """
    found = []
    for name in sorted(names, key=len, reverse=True):
        text, hits = re.subn(rf"(?<![a-z]){re.escape(_plain(name))}(?![a-z])", " ", text)
        if hits:
            found.append(name)
    return found


def place_text(row) -> str:
    """Where a result is.

    NWDP's catalogue gives no location, only the organisation, so use the state or basin
    that the dataset title names. Blank when it names none.
    """
    location = row.get("Location")
    location = "" if location is None or pd.isna(location) else str(location)
    if row.get("Source") != "NWDP":
        return location
    organisation = _plain(row.get("Provider") or location)
    title = _plain(row.get("Title", ""))
    # without the organisation, so "B B M Board, Chandigarh" does not put its data in Chandigarh
    rest = title.replace(organisation, " ") if organisation else title
    found = _named(rest, INDIAN_STATES + INDIAN_BASINS)
    if not found:  # a state department's data is that state's
        found = [s for s in INDIAN_STATES if organisation.startswith(_plain(s))]
    return ", ".join(dict.fromkeys(found))


def coverage_text(row) -> str:
    if not bool(row.get("CoverageKnown")):
        return "unknown"
    s, e = row.get("CoverageStart"), row.get("CoverageEnd")
    return f"{str(s)[:10]} to {str(e)[:10]}"


def review_value(df: pd.DataFrame, i, col: str) -> str:
    """Display text for one cell; missing values are blank, never the word 'None'."""
    if col == "Place":
        return place_text(df.loc[i])
    if col == "Coverage":
        return coverage_text(df.loc[i])
    if col not in df.columns:
        return ""
    v = df.at[i, col]
    if v is None or (not isinstance(v, (list, tuple)) and pd.isna(v)):
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return ", ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)


def source_status_lines(df: Optional[pd.DataFrame]) -> List[dict]:
    """One dict per source: text, level ('ok' | 'partial' | 'failed'), detail (tooltip)."""
    if df is None:
        return []
    out = []
    statuses = df.attrs.get("source_status")
    if not statuses:
        return [{"source": "?", "level": "partial", "text": "search provenance unavailable",
                 "detail": "This table has lost its search status (it was built or filtered by hand)."}]
    for st in statuses:
        level = "failed" if not st["ok"] else ("partial" if not st["complete"] else "ok")
        text = {"failed": f"{st['source']}: FAILED", "partial": f"{st['source']}: PARTIAL ({st['rows']})",
                "ok": f"{st['source']}: {st['rows']} found"}[level]
        bits = []
        if st.get("error"):
            bits.append(f"Error: {st['error']}")
        if st.get("note"):
            bits.append(st["note"])
        for reason, n in (st.get("dropped") or {}).items():
            bits.append(f"{n} dropped: {reason}")
        if st.get("endpoint"):
            bits.append(f"Endpoint: {st['endpoint']}")
        out.append({"source": st["source"], "level": level, "text": text, "detail": "\n".join(bits)})
    return out


def text_filter(df: pd.DataFrame, text: str) -> pd.Series:
    """Boolean mask: every whitespace-separated word must appear in Variable/Title/Location (case-insensitive)."""
    if df is None or df.empty:
        return pd.Series([], dtype=bool)
    words = [w for w in (text or "").lower().split() if w]
    blob = (df["Variable"].fillna("") + " " + df["Title"].fillna("") + " " + df["Location"].fillna("")).str.lower()
    mask = pd.Series(True, index=df.index)
    for w in words:
        mask &= blob.str.contains(w, regex=False)
    return mask


def add_to_basket(basket: Optional[pd.DataFrame], results: pd.DataFrame, idx: Iterable) -> pd.DataFrame:
    """Add rows (by index of *results*) to the basket, skipping duplicates. Provenance attrs are kept."""
    new = results.loc[list(idx)]
    if basket is None or basket.empty:
        merged = new.copy()
    else:
        merged = pd.concat([basket, new])
        merged = merged[~merged.duplicated(subset=["Source", "ID"], keep="first")]
    merged = merged.reset_index(drop=True)
    merged.attrs.update(results.attrs)
    return merged


def remove_from_basket(basket: pd.DataFrame, positions: Iterable[int]) -> pd.DataFrame:
    keep = basket.drop(basket.index[list(positions)]).reset_index(drop=True)
    keep.attrs.update(basket.attrs)
    return keep


def parse_period_inputs(start: str, end: str):
    """Blank means open-ended. Returns None or (start, end) for the engine."""
    s, e = (start or "").strip(), (end or "").strip()
    if not s and not e:
        return None
    return (s or None, e or None)


def summarise_fetch(run: pd.DataFrame) -> str:
    counts = run["status"].value_counts().to_dict() if len(run) else {}
    order = ["saved", "skipped", "empty", "cancelled", "error"]
    parts = [f"{counts[k]} {k}" for k in order if k in counts]
    rows = int(pd.to_numeric(run.get("records"), errors="coerce").fillna(0).sum()) if len(run) else 0
    text = f"{len(run)} item{'' if len(run) == 1 else 's'}: " + ", ".join(parts) + f"; {rows:,} records"
    short = int(run["complete"].eq(False).sum()) if "complete" in run.columns else 0
    return text + (f". {short} cut short (see Details)" if short else "")


def progress_text(event: dict) -> str:
    kind = event.get("event")
    if kind == "item_start":
        return f"[{event.get('index')}/{event.get('total')}] {event.get('title') or event.get('id')}"
    if kind == "page":
        tot = event.get("total")
        return f"  {event.get('title') or event.get('id')}: {event.get('read')} of {tot if tot else '?'} records"
    if kind == "item_done":
        return f"[{event.get('index')}/{event.get('total')}] {event.get('status')}: {event.get('title') or event.get('id')}"
    return str(event)


# --- selection and retry ----------------------------------------------------

def row_keys(df: pd.DataFrame) -> list:
    """(Source, ID) for every catalog row: the identity used for selection."""
    return list(zip(df["Source"].astype(str), df["ID"].astype(str)))


def pick_rows(catalog: pd.DataFrame, keys) -> pd.DataFrame:
    """The full catalog rows (hidden columns and provenance kept) whose key is in *keys*."""
    out = catalog[[k in keys for k in row_keys(catalog)]].copy()
    out.attrs.update(catalog.attrs)
    return out


def needs_retry(run: pd.DataFrame) -> pd.Series:
    """Items that failed, were cancelled, or were saved incomplete."""
    return run["status"].isin(["error", "cancelled"]) | run["complete"].eq(False)


def combine_runs(previous: Optional[pd.DataFrame], new: pd.DataFrame) -> pd.DataFrame:
    """Results after a retry: new items replace old ones; a retry that got no file keeps the old file."""
    if previous is None:
        return new
    old = {(r["source"], r["id"]): r for r in previous.to_dict("records")}
    for item in new.to_dict("records"):
        key = (item["source"], item["id"])
        # pandas turns a missing path into None or NaN depending on version
        if pd.notna(item.get("path")) or pd.isna(old.get(key, {}).get("path")):
            old[key] = item
    return pd.DataFrame(list(old.values()), columns=new.columns)


def update_manifest(path, run: pd.DataFrame) -> None:
    """List every item of a combined run in the retry's manifest.

    ``load(folder)`` reads only the newest manifest, which would otherwise hold
    just the retried items.
    """
    file = Path(path)
    doc = json.loads(file.read_text())
    doc["items"] = json.loads(run.to_json(orient="records"))  # NaN becomes null
    doc["note"] = "combined with the earlier run of this download after a retry"
    file.write_text(json.dumps(doc, indent=2))


SAVED_COLUMNS = ["source", "id", "title", "status", "path", "records", "req_start", "req_end",
                 "complete", "downloaded", "order", "endpoint", "dataset", "windowed"]


def _saved_path(recorded: str, folder: Path, output_dir) -> Optional[Path]:
    """Where a manifest's file is now.

    Manifests record paths relative to wherever the download ran (``output/cwc/…``), so the
    part below the download folder is looked up next to the manifest first. That also finds
    files in a folder that was since moved.
    """
    path = Path(recorded)
    if output_dir is not None:
        try:
            beside = folder / path.relative_to(output_dir)
            if beside.is_file():
                return beside.resolve()
        except ValueError:
            pass
    return path.resolve() if path.is_absolute() and path.is_file() else None


def saved_items(folder):
    """Files that the manifests in *folder* list as saved: one row per file, and notes.

    All manifests are read, not only the newest. A file listed by several runs appears once,
    described by the run that last wrote it.
    """
    from hydroswift.core.tidy import wrong_groundwater_file

    folder = Path(folder).expanduser()
    notes: List[str] = []
    if not folder.is_dir():
        return pd.DataFrame(columns=SAVED_COLUMNS), [f"`{folder}` is not a folder."]
    manifests = []
    for file in folder.glob("manifest*.json"):
        try:
            doc = json.loads(file.read_text())
            manifests.append((str(doc.get("created", "")), file.stat().st_mtime, doc))
        except (ValueError, OSError, AttributeError):
            notes.append(f"{file.name} could not be read.")
    if not manifests:
        return pd.DataFrame(columns=SAVED_COLUMNS), notes + [
            "No manifest*.json here. Pick the folder you downloaded into, not a folder inside it."]

    found: dict = {}
    missing, unmarked, groundwater = set(), set(), set()
    for order, (created, _, doc) in enumerate(sorted(manifests, key=lambda m: m[:2])):
        output_dir = (doc.get("options") or {}).get("output_dir")
        for item in doc.get("items", []):
            if item.get("status") not in ("saved", "skipped") or not item.get("path"):
                continue
            path = _saved_path(item["path"], folder, output_dir)
            if path is None:
                missing.add(item["path"])
                continue
            # a "skipped" run reused the file, so it does not replace the run that wrote it
            if item["status"] == "skipped" and str(path) in found:
                continue
            # same rule as resume: such files were saved before rows were filtered by station
            if item.get("source") == "WRIS" and item.get("complete") is None:
                unmarked.add(str(path))
                found.pop(str(path), None)
                continue
            unmarked.discard(str(path))
            if wrong_groundwater_file(item):
                groundwater.add(str(path))
                found.pop(str(path), None)
                continue
            groundwater.discard(str(path))
            found[str(path)] = {**{c: item.get(c) for c in SAVED_COLUMNS}, "status": "saved",
                                "path": str(path), "downloaded": created[:10], "order": order}
    if missing:
        notes.append(f"{len(missing)} listed files are no longer there.")
    if unmarked:
        notes.append(f"{len(unmarked)} India-WRIS files from an older version are left out: they may hold other "
                     "stations' readings or only part of the data. Download them again to use them.")
    if groundwater:
        notes.append(f"{len(groundwater)} India-WRIS groundwater files are left out: an older version saved river "
                     "water levels under that name. Download them again.")
    paged = sum(1 for it in found.values() if it.get("source") == "WRIS" and it.get("windowed") is not True)
    if paged:
        notes.append(f"{paged} India-WRIS files from an older version may be missing readings or repeat them. "
                     "They are listed; download them again for complete data.")
    items = pd.DataFrame(list(found.values()), columns=SAVED_COLUMNS)
    items["records"] = pd.to_numeric(items["records"], errors="coerce")
    return items.sort_values(["title", "source", "order"], kind="stable").reset_index(drop=True), notes


def load_saved(items: pd.DataFrame):
    """Tidy data for rows of :func:`saved_items`, and how many overlapping readings were dropped.

    Two files can cover the same station and dates (different periods asked for). The reading
    from the newer file is kept. Repeats inside one file are left as the source sent them.
    """
    from hydroswift.core.tidy import load

    tidy = load(items)
    if tidy.empty:
        return tidy, 0
    rank = tidy["file"].map({str(Path(p)): o for p, o in zip(items["path"], items["order"])})
    # a second sort key, so two files written by the same run are told apart too
    rank = rank * len(items) + tidy["file"].map({str(Path(p)): i for i, p in enumerate(items["path"])})
    keys = tidy[["source", "station_id", "station_name", "variable", "time"]]
    group = keys.fillna({"station_id": "", "station_name": ""}).groupby(list(keys.columns), sort=False).ngroup()
    keep = rank == rank.groupby(group).transform("max")
    out = tidy[keep].reset_index(drop=True)
    out.attrs.update(tidy.attrs)
    return out, int((~keep).sum())


def period_label(start, end) -> str:
    """Dates a download asked for, as years when they are whole years; "all" when unlimited."""
    first = str(start) if pd.notna(start) and start else ""
    last = str(end) if pd.notna(end) and end else ""
    if not first and not last:
        return "all"
    if (not first or first.endswith("-01-01")) and (not last or last.endswith("-12-31")):
        first, last = first[:4], last[:4]
    return f"{first or '…'} to {last or '…'}"


def shared_period(items: pd.DataFrame):
    """``(start, end)`` when every file was asked for the same dates, else None.

    Completeness is measured against this window, so a mix of windows has none.
    """
    pairs = set(zip(items["req_start"], items["req_end"]))
    if len(pairs) != 1:
        return None
    start, end = pairs.pop()
    if not (isinstance(start, str) and isinstance(end, str)):
        return None
    return start, end
