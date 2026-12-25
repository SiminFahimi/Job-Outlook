"""Download helper: caches raw files and records where each one came from."""
import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from job_outlook.paths import METADATA, ROOT

PROVENANCE = METADATA / "provenance.json"
_lock = threading.Lock()  # several downloads run at once; only one may write the log


def new_session() -> requests.Session:
    """A connection that tries again after temporary server errors."""
    session = requests.Session()
    # Only GET is retried by default, which is what we want: retries are safe there.
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "python-requests (academic research script)"
    return session


def _record(path: Path, url: str, request_body: dict | None) -> None:
    """Write down where a file came from, when, and its checksum."""
    entry = {
        "url": url,
        "request_body": request_body,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    with _lock:
        PROVENANCE.parent.mkdir(parents=True, exist_ok=True)
        log = json.loads(PROVENANCE.read_text()) if PROVENANCE.exists() else {}
        log[str(path.relative_to(ROOT))] = entry
        PROVENANCE.write_text(json.dumps(log, indent=2, sort_keys=True) + "\n")


def fetch(url: str, path: Path, *, params=None, json_body: dict | None = None,
          refresh: bool = False, timeout: int = 90) -> Path:
    """Save `url` to `path` unless it is already there. Raises on any HTTP error."""
    if path.exists() and not refresh:
        return path
    session = new_session()
    if json_body is None:
        response = session.get(url, params=params, timeout=timeout)
    else:
        response = session.post(url, json=json_body, timeout=timeout)
    response.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write to a temporary name first, so an interrupted run never leaves a half file.
    partial = path.with_name(path.name + ".part")
    partial.write_bytes(response.content)
    partial.replace(path)
    _record(path, response.url, json_body)
    return path
