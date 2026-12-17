"""Create a single-file viewer with no remote dependencies."""

from pathlib import Path
import argparse, base64, gzip

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--data", default="results/low/viewer-data.json", type=Path)
parser.add_argument("--out", default="demo/low/index.html", type=Path)
args = parser.parse_args()
data = base64.b64encode(gzip.compress(args.data.read_bytes(), mtime=0)).decode("ascii")
html = Path("demo/low/viewer.in").read_text(encoding="utf-8").replace("@DATA@", data)
args.out.write_text(html, encoding="utf-8")
