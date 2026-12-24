"""Project folders, resolved relative to this file so nothing is hardcoded."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
METADATA = ROOT / "data" / "metadata"
FIGURES = ROOT / "reports" / "figures"
AUDIT = ROOT / "reports" / "dataset_audit"
MODELS = ROOT / "models"
