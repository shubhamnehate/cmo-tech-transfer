"""
utils.py - Shared utilities, data loaders, and helper functions.
"""

import os
import yaml
import logging
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Optional, Union

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config" / "config.yaml"
DATA_DIR = BASE_DIR / "data" / "sample_data"
OUTPUT_DIR = BASE_DIR / "output"


def load_config(config_path: Optional[Path] = None) -> dict:
    """Load YAML configuration file."""
    path = config_path or CONFIG_PATH
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with open(path, "r") as fh:
        return yaml.safe_load(fh)


def ensure_output_dir(subdir: Optional[str] = None) -> Path:
    """Create and return the output directory (optionally with subdirectory)."""
    target = OUTPUT_DIR / subdir if subdir else OUTPUT_DIR
    target.mkdir(parents=True, exist_ok=True)
    return target


def load_csv(filename: str, data_dir: Optional[Path] = None) -> pd.DataFrame:
    """Load a CSV file from the data directory."""
    directory = data_dir or DATA_DIR
    filepath = directory / filename
    if not filepath.exists():
        raise FileNotFoundError(f"Data file not found: {filepath}")
    df = pd.read_csv(filepath, dtype=str)
    df.columns = [c.strip() for c in df.columns]
    return df


def timestamp_label() -> str:
    """Return a filesystem-safe timestamp string (YYYYMMDD_HHMMSS)."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def format_percent(value: float) -> str:
    return f"{value:.1f}%"


def numeric_or_nan(val: str) -> float:
    """Safely coerce a string to float, returning NaN on failure."""
    try:
        return float(val)
    except (ValueError, TypeError):
        return float("nan")


def parse_range(range_str: str) -> tuple:
    """
    Parse a range string like '20 - 25' or '>=18' into (low, high).
    Returns (None, None) if parsing fails.
    """
    range_str = str(range_str).strip()
    if " - " in range_str:
        parts = range_str.split(" - ")
        try:
            return float(parts[0]), float(parts[1])
        except ValueError:
            return None, None
    if range_str.startswith("<="):
        try:
            return None, float(range_str[2:])
        except ValueError:
            return None, None
    if range_str.startswith(">="):
        try:
            return float(range_str[2:]), None
        except ValueError:
            return None, None
    val = numeric_or_nan(range_str)
    if not pd.isna(val):
        return val, val
    return None, None


def ranges_overlap(range_a: str, range_b: str) -> bool:
    """Return True if two range strings have any numerical overlap."""
    lo_a, hi_a = parse_range(range_a)
    lo_b, hi_b = parse_range(range_b)

    # Replace None with sentinel values
    lo_a = lo_a if lo_a is not None else float("-inf")
    hi_a = hi_a if hi_a is not None else float("inf")
    lo_b = lo_b if lo_b is not None else float("-inf")
    hi_b = hi_b if hi_b is not None else float("inf")

    try:
        return lo_a <= hi_b and lo_b <= hi_a
    except TypeError:
        return False


def setup_logging(level: str = "INFO") -> None:
    """Configure root logger format and level."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
