"""Shared raw-download paths, preserving existing names when they fit."""

import hashlib
from pathlib import Path
import re


def raw_folder(raw_dir, year, codes, agency):
    """Use the sorted PSC list up to 255 bytes, otherwise its SHA-256 digest.

    The full code list remains in request.json, where readers verify the filters.
    Short selections retain their historical paths, including the release bundle.
    """
    codes = sorted(set(code.upper() for code in codes))
    if not codes or any(re.fullmatch(r"[A-Z0-9]{4}", code) is None for code in codes):
        raise ValueError("Require nonempty four-character PSC codes")
    if agency not in {"awarding", "funding"} or not 2001 <= year <= 9999:
        raise ValueError("Require a valid agency and fiscal year")
    selection = "-".join(codes)
    prefix = f"fy{year}_{agency}_"
    name = prefix + selection
    if len(name.encode("utf-8")) > 255:
        name = prefix + "psc-sha256-" + hashlib.sha256(selection.encode("ascii")).hexdigest()
    return Path(raw_dir) / name
