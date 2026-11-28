# The present code is developed during a contest called « HI!CKATHON » organized at the
# request of HEC Paris and Institut Polytechnique de Paris, in the context of the Hi ! PARIS Center.
# License: LGPL v3.
"""Preprocessing of the Hi!ckathon #7 parliamentary-speech dataset.

Stateless cleaning, so the exact same function runs on the full train/test files and on the
10,000-row sample used during the live code assessment.

The raw folder (``data/``) is **read-only**: nothing is ever written there. Everything produced
by this module goes to a second, separate data source (``data_clean/``):

    data_clean/raw/<name>.parquet     raw copy as parquet (read cache, identical content)
    data_clean/<name>_clean.parquet   cleaned dataset

Usage (CLI)::

    python preprocess/preprocess.py --data-dir data --out-dir data_clean

Usage (Python)::

    from preprocess import load_raw, clean_dataframe
    df = clean_dataframe(load_raw("data", "x_train_final"))
"""
from __future__ import annotations

import argparse
import re
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------
RAW_FILES = ["x_train_final", "x_test_final", "x_Italia", "sample_x_test", "y_test_zero"]
TARGETS = ["valence_chunks_weighted_mean", "arousal_chunks_weighted_mean"]
META_COLS = ["id", "clean_text", "date", "source"]

SOURCE_LANG = {"assemblee": "fr", "senat": "fr", "uk_commons": "en", "us_congress": "en", "italia": "it"}
SOURCE_COUNTRY = {"assemblee": "FR", "senat": "FR", "uk_commons": "UK", "us_congress": "US", "italia": "IT"}

# Exact duplicates (|r| = 1.0 on the train set): keep the first, drop the second.
REDUNDANT_COLS = ["ctx_high_arousal_fraction"]  # == nrc_A_fraction_above_060

# Texts that carry no speech content (video placeholders on the Assemblée website).
PLACEHOLDER_PATTERNS = [
    r"disponible uniquement en vid[ée]o",
    r"intervention uniquement disponible en vid[ée]o",
]

# US Congressional Record speeches start with the speaker's name ("Mr. UPTON. Mr. Speaker, ...").
# The name is personal data and a source-identity shortcut: we strip it (règlement art. 7 bis).
# Handles "Mr. McGOVERN.", "Ms. JACKSON LEE.", "Mr. LINCOLN DIAZ-BALART of Florida.".
US_SPEAKER_PREFIX = re.compile(
    r"^\s*(?:Mr|Mrs|Ms|Miss|Dr)\.\s+"
    r"(?:[A-Z][A-Za-z'\-]*[A-Z][A-Za-z'\-]*)(?:\s+[A-Z][A-Za-z'\-]*[A-Z][A-Za-z'\-]*)*"  # all-caps-ish names
    r"(?:\s+of\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)?\.\s+"
)


# --------------------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------------------
DEFAULT_CACHE_DIR = Path("data_clean") / "raw"


def load_raw(data_dir: str | Path, name: str, columns: list[str] | None = None,
             cache_dir: str | Path | None = DEFAULT_CACHE_DIR) -> pd.DataFrame:
    """Load an organizers' file **without modifying** ``data_dir``.

    The CSV is read with pyarrow (multithreaded, handles newlines inside texts). If ``cache_dir``
    is given, an identical parquet copy is stored there (outside ``data_dir``) and reused next time.

    Args:
        data_dir: read-only folder containing the organizers' files.
        name: file stem, e.g. ``"x_train_final"``.
        columns: optional subset of columns to read.
        cache_dir: where to keep the parquet copy (``None`` = no cache, read the CSV every time).
    """
    import pyarrow.csv as pv
    import pyarrow.parquet as pq

    if cache_dir is not None:
        cache = Path(cache_dir) / f"{name}.parquet"
        if cache.resolve().parent == Path(data_dir).resolve():
            raise ValueError("cache_dir must be outside data_dir (raw data is read-only)")
        if cache.exists():
            return pd.read_parquet(cache, columns=columns)
    table = pv.read_csv(Path(data_dir) / f"{name}.csv",
                        parse_options=pv.ParseOptions(newlines_in_values=True))
    if cache_dir is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, cache)
    df = table.to_pandas()
    return df[columns] if columns else df


def feature_columns(df: pd.DataFrame) -> list[str]:
    """Numeric companion measures provided by the organizers (everything except meta/targets)."""
    return [c for c in df.columns if c not in META_COLS + TARGETS and pd.api.types.is_numeric_dtype(df[c])]


def family_of(col: str) -> str:
    """Return the dictionary family (A, B, D, F, G, H) of a companion-measure column."""
    for prefix, fam in [("nrc_", "B_nrc"), ("glove_mean_", "D_glove"), ("native_", "F_native"),
                        ("en_", "G_en"), ("ctx_", "H_ctx")]:
        if col.startswith(prefix):
            return fam
    return "A_surface"


# --------------------------------------------------------------------------------------
# Cleaning steps
# --------------------------------------------------------------------------------------
def parse_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Parse ``date`` and derive year / month / day-of-week.

    Some raw dates are invalid (e.g. ``2015-00-26``: month 00). We keep the year from the string
    and leave month/day as NaN instead of dropping the row (test rows can't be dropped).
    """
    raw = df["date"].astype("string")
    dt = pd.to_datetime(raw, errors="coerce", format="%Y-%m-%d")
    df["date"] = dt
    year_from_str = pd.to_numeric(raw.str[:4], errors="coerce").astype("Float64")
    df["year"] = dt.dt.year.astype("Float64").fillna(year_from_str).astype("Int16")
    df["month"] = dt.dt.month.astype("Int8")
    df["dayofweek"] = dt.dt.day_of_week.astype("Int8")
    df["date_invalid"] = dt.isna().astype("int8")
    return df


def normalize_text(text: pd.Series) -> pd.Series:
    """Unify whitespace and quotes; keep case and punctuation (they carry emotion)."""
    return (text.fillna("")
                .str.replace(" ", " ", regex=False)
                .str.replace(r"[’`´]", "'", regex=True)
                .str.replace(r"[«»“”]", '"', regex=True)
                .str.replace(r"\s+", " ", regex=True)
                .str.strip())


def add_text_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Create ``text`` (cleaned, speaker name removed) and content flags."""
    text = normalize_text(df["clean_text"])
    is_us = df["source"].eq("us_congress") if "source" in df else pd.Series(False, index=df.index)
    text = text.where(~is_us, text.str.replace(US_SPEAKER_PREFIX, "", regex=True))
    df["text"] = text
    df["is_placeholder"] = text.str.contains("|".join(PLACEHOLDER_PATTERNS), case=False, regex=True).astype("int8")
    df["n_words_raw"] = text.str.count(r"\S+").astype("int32")
    df["is_short"] = (df["n_words_raw"] <= 3).astype("int8")
    return df


def add_source_columns(df: pd.DataFrame, default_source: str | None = None) -> pd.DataFrame:
    """Add ``lang`` / ``country`` and one-hot source indicators."""
    if "source" not in df:
        df["source"] = default_source
    df["lang"] = df["source"].map(SOURCE_LANG).astype("category")
    df["country"] = df["source"].map(SOURCE_COUNTRY).astype("category")
    for s in ["assemblee", "senat", "uk_commons", "us_congress"]:
        df[f"src_{s}"] = df["source"].eq(s).astype("int8")
    df["source"] = df["source"].astype("category")
    return df


def downcast(df: pd.DataFrame) -> pd.DataFrame:
    """float64 -> float32 (halves memory, no meaningful precision loss for these features)."""
    f64 = df.select_dtypes("float64").columns
    df[f64] = df[f64].astype("float32")
    return df


def clean_dataframe(df: pd.DataFrame, default_source: str | None = None,
                    drop_redundant: bool = True) -> pd.DataFrame:
    """Full stateless cleaning pipeline (same output for train, test, sample and Italy).

    Args:
        df: raw dataframe as loaded by :func:`load_raw`.
        default_source: source to assign when the file has no ``source`` column (``"italia"``).
        drop_redundant: drop columns that exactly duplicate another column.
    """
    df = df.copy()
    df = add_source_columns(df, default_source)
    df = parse_dates(df)
    df = add_text_columns(df)
    if drop_redundant:
        df = df.drop(columns=[c for c in REDUNDANT_COLS if c in df.columns])
    return downcast(df)


# --------------------------------------------------------------------------------------
# Thematic dictionary (10 target themes, FR / EN / IT)
# --------------------------------------------------------------------------------------
def load_themes(path: str | Path) -> dict[str, dict[str, list[str]]]:
    """Read ``dictionnaire_thematiques_parlement.xlsx`` -> {theme: {"fr": [...], "en": [...], "it": [...]}}."""
    themes = {}
    for sheet, raw in pd.read_excel(path, sheet_name=None, header=None).items():
        header_row = raw.index[raw.iloc[:, 0].astype(str).str.strip().eq("N°")][0]
        tab = raw.iloc[header_row + 1:, 1:4].dropna(how="all")
        tab.columns = ["fr", "en", "it"]
        themes[sheet] = {lang: tab[lang].dropna().astype(str).str.strip().tolist() for lang in ["fr", "en", "it"]}
    return themes


def add_theme_flags(df: pd.DataFrame, themes: dict[str, dict[str, list[str]]]) -> pd.DataFrame:
    """Add one 0/1 column per theme: does the speech mention one of its terms (in its own language)?"""
    lang = df["source"].astype(str).map(SOURCE_LANG)
    low = df["text"].str.lower()
    flags = {}
    for theme, terms in themes.items():
        flag = np.zeros(len(df), dtype="int8")
        for lg in ["fr", "en", "it"]:
            mask = (lang == lg).to_numpy()
            if not mask.any() or not terms[lg]:
                continue
            pattern = r"\b(?:" + "|".join(re.escape(t.lower()) for t in sorted(terms[lg], key=len, reverse=True)) + r")\b"
            flag[mask] = low[mask].str.contains(pattern, regex=True).to_numpy()
        flags[theme_column(theme)] = flag
    return pd.concat([df, pd.DataFrame(flags, index=df.index)], axis=1)


def theme_column(theme: str) -> str:
    """'01 Économie & emploi' -> 'theme_economie_emploi' (ASCII, snake_case)."""
    name = unicodedata.normalize("NFKD", theme.split(" ", 1)[-1]).encode("ascii", "ignore").decode()
    return "theme_" + re.sub(r"\W+", "_", name.lower()).strip("_")


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------
def main() -> None:
    """Clean every raw file and write ``<out-dir>/<name>_clean.parquet``."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", default="data", help="raw organizers' files (read-only)")
    ap.add_argument("--out-dir", default="data_clean", help="second data source for clean files")
    ap.add_argument("--no-themes", action="store_true", help="skip thematic flags (faster)")
    args = ap.parse_args()

    out = Path(args.out_dir)
    if out.resolve() == Path(args.data_dir).resolve():
        raise ValueError("--out-dir must differ from --data-dir (raw data is read-only)")
    out.mkdir(parents=True, exist_ok=True)
    themes = None if args.no_themes else load_themes(Path(args.data_dir) / "dictionnaire_thematiques_parlement.xlsx")

    for name, default_source in [("x_train_final", None), ("x_test_final", None),
                                 ("sample_x_test", None), ("x_Italia", "italia")]:
        t0 = time.time()
        raw = load_raw(args.data_dir, name, cache_dir=out / "raw")
        df = clean_dataframe(raw, default_source=default_source)
        if themes:
            df = add_theme_flags(df, themes)
        df.to_parquet(out / f"{name}_clean.parquet", index=False)
        print(f"{name}: {df.shape} -> {out / (name + '_clean.parquet')} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
