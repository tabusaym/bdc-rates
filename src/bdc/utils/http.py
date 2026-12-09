"""Polite HTTP helpers with an on-disk raw cache.

Raw files are written once and never edited. Re-running a download skips files
that already exist unless ``refresh=True`` (used only for the current, still
changing period, e.g. this quarter's EDGAR index).
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import requests

# SEC asks automated clients to identify themselves. Set SEC_USER_AGENT to
# "<name> <email>" locally; the default is a generic research client string.
SEC_USER_AGENT = os.environ.get("SEC_USER_AGENT", "bdc-rates-research research@example.org")
_SEC_MIN_INTERVAL = 0.12  # SEC fair-access limit is 10 req/s; stay under it
_last_sec_call = 0.0
_lock = threading.Lock()

_session = requests.Session()


def sec_get(url: str, retries: int = 4) -> requests.Response:
    global _last_sec_call
    for attempt in range(retries):
        with _lock:  # global pacing across threads
            wait = _SEC_MIN_INTERVAL - (time.time() - _last_sec_call)
            if wait > 0:
                time.sleep(wait)
            _last_sec_call = time.time()
        r = _session.get(url, headers={"User-Agent": SEC_USER_AGENT, "Accept-Encoding": "gzip, deflate"}, timeout=60)
        if r.status_code == 200:
            return r
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
    r.raise_for_status()
    return r


def cached_download(url: str, dest: Path, getter=sec_get, refresh: bool = False) -> Path:
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 0 and not refresh:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = getter(url)
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(r.content)
    tmp.replace(dest)
    return dest
