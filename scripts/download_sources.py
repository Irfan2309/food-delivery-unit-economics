"""Cache official PDF disclosures and record provenance alongside each download."""

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
SOURCES = {
    "talabat-fy2025.pdf": "https://ir.talabat.com/wp-content/uploads/2026/03/20260331_talabat-Annual-Report-2025-En-Interactive.pdf",
    "talabat-q3-2026.pdf": "https://ir.talabat.com/wp-content/uploads/2026/11/20261113_talabat-Q326-Results-Press-Release-En.pdf",
    "talabat-q3-2026-presentation.pdf": "https://ir.talabat.com/wp-content/uploads/2026/11/20261113_talabat-Q3-2026-results-presentation-En.pdf",
    "delivery-hero-fy2025.pdf": "https://ir.deliveryhero.com/media/document/51222150-5c1c-46db-977b-a078706cccdf/assets/DE000A2E4K43-JA-2025-EQ-E-00.pdf?disposition=inline",
}


def download(directory: Path, filename: str, url: str) -> str:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / filename
    receipt = target.with_suffix(".json")
    if target.is_file() and receipt.is_file():
        record = json.loads(receipt.read_text(encoding="utf-8"))
        with target.open("rb") as cached:
            if (
                record["url"] == url
                and hashlib.file_digest(cached, "sha256").hexdigest()
                == record["sha256"]
            ):
                return "cached"

    with requests.get(url, timeout=(10, 60), stream=True) as response:
        response.raise_for_status()
        with NamedTemporaryFile(dir=directory, delete=False) as temp:
            pending = Path(temp.name)
            try:
                digest = hashlib.sha256()
                for block in response.iter_content(65536):
                    temp.write(block)
                    digest.update(block)
                temp.close()
                with pending.open("rb") as pdf:
                    if pdf.read(5) != b"%PDF-":
                        raise ValueError("publisher returned a non-PDF response")
                pending.replace(target)
            finally:
                temp.close()
                pending.unlink(missing_ok=True)

    record = dict(
        url=url,
        filename=filename,
        retrieved_date=datetime.now(UTC).date().isoformat(),
        sha256=digest.hexdigest(),
    )
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=directory, delete=False
    ) as meta:
        json.dump(record, meta, indent=2)
    Path(meta.name).replace(receipt)
    return "downloaded"


def main() -> int:
    failed = False
    for filename, url in SOURCES.items():
        try:
            print(filename, download(RAW, filename, url))
        except (requests.RequestException, OSError, ValueError, KeyError) as error:
            print(f"{filename}: {error}. Official source: {url}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
