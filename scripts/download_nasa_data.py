"""Download the NASA PCoE Li-ion "Battery Data Set" and copy the four cells
used in this project (B0005, B0006, B0007, B0018) into data/raw/.

Usage:  python scripts/download_nasa_data.py

The data set is public and is NOT redistributed in this repository.
If the automatic download fails (NASA has moved this file before), download
"5. Battery Data Set" by hand from
https://www.nasa.gov/ames/intelligent-systems/pcoe/datasets/
and put the four .mat files into data/raw/.
"""
import io
import sys
import zipfile
import urllib.request
from pathlib import Path

URL = "https://phm-datasets.s3.amazonaws.com/NASA/5.+Battery+Data+Set.zip"
CELLS = ["B0005", "B0006", "B0007", "B0018"]
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def extract_cells(zip_bytes: bytes) -> list:
    """The NASA archive contains nested zips; walk them and keep the 4 cells."""
    found = []
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        for name in zf.namelist():
            stem = Path(name).stem
            if name.lower().endswith(".zip"):
                found += extract_cells(zf.read(name))
            elif name.lower().endswith(".mat") and stem in CELLS:
                (RAW / f"{stem}.mat").write_bytes(zf.read(name))
                found.append(stem)
    return found


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    missing = [c for c in CELLS if not (RAW / f"{c}.mat").exists()]
    if not missing:
        print("All four cells already in", RAW)
        return 0
    print("Downloading", URL)
    try:
        with urllib.request.urlopen(URL, timeout=120) as r:
            data = r.read()
    except Exception as exc:  # network, 403, moved file ...
        print(f"Download failed: {exc}\nPlease download the data set by hand (see the docstring).")
        return 1
    found = sorted(set(extract_cells(data)))
    print("Saved:", ", ".join(found) or "nothing")
    return 0 if set(found) >= set(missing) else 1


if __name__ == "__main__":
    sys.exit(main())
