"""Occupation codes: cleaning, and moving between levels of ISCO-08."""
import pandas as pd


def isco_digits(code: str) -> str | None:
    """'OC251' -> '251'. Totals, 'NRP' and grouped codes such as 'OC1-3' -> None."""
    digits = code.removeprefix("OC")
    return digits if code.startswith("OC") and digits.isdigit() else None


def with_isco_level(frame: pd.DataFrame, level: int, column: str = "isco08") -> pd.DataFrame:
    """Rows whose code has exactly `level` digits, with a clean `isco` column."""
    out = frame.assign(isco=frame[column].map(isco_digits))
    return out[out["isco"].str.len() == level].copy()


def is_country(geo: pd.Series) -> pd.Series:
    """Two-letter codes are countries; 'DE1' is a region, 'EU27_2020' an aggregate."""
    return geo.str.fullmatch(r"[A-Z]{2}")


def harmonise_ssyk(codes: pd.Series, taxonomy_codes: set[str]) -> pd.Series:
    """Bring SCB's SSYK codes to the detail used in the job ads.

    SCB splits managers by level (1211, 1212) while the ads use one group (1210).
    A manager code missing from the ad taxonomy is therefore moved to its 3-digit
    group plus "0", if that group exists. Everything else is left as it is.
    """
    def convert(code: str) -> str:
        group = code[:3] + "0"
        if code not in taxonomy_codes and code.startswith("1") and group in taxonomy_codes:
            return group
        return code
    return codes.map(convert)
