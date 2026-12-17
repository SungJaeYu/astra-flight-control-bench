"""Expand the archived flight logs for offline checks. Do not overwrite changed files."""

from pathlib import Path
import gzip, json, re
from hashlib import sha256


def save(path, data):
    path.parent.mkdir(exist_ok=True)
    if path.is_symlink() or path.parent.is_symlink():
        raise RuntimeError(f"Refusing a symbolic link at {path}")
    if path.exists():
        if path.read_bytes() != data:
            raise FileExistsError(f"Keep {path} or unpack in another directory")
    else:
        with path.open("xb") as f:
            f.write(data)


def main():
    seen = set()
    with gzip.open("data/low/events.jsonl.gz", "rt", encoding="utf8") as f:
        for line in f:
            record = json.loads(line)
            name = record["id"]
            if not re.fullmatch(r"[ABCD][123]_(?:10|[1-9])", name) or name in seen:
                raise ValueError(f"Bad flight id {name!r}")
            seen.add(name)
            data = json.dumps(record["flight"], ensure_ascii=False, indent=1).encode(
                "utf8"
            )
            if sha256(data).hexdigest() != record["sha256"]:
                raise ValueError(name)
            save(Path("flights", name + ".json"), data)
            if record["timing"] is not None:
                save(
                    Path("timing", name + ".json"),
                    json.dumps(record["timing"]).encode("utf8"),
                )
    if len(seen) != 120:
        raise ValueError(f"Expected 120 flights, found {len(seen)}")
    save(Path("flights/CLI_VERSION"), Path("data/low/CLI_VERSION").read_bytes())
    print(f"{len(seen)} scored flights unpacked")


if __name__ == "__main__":
    main()
