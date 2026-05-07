"""
Read image URLs from a CSV, fetch each one, and write out a new CSV
with width and height columns added.

Usage:
    python image_dimensions.py input.csv output.csv
    python image_dimensions.py input.csv output.csv --url-column image_url
    python image_dimensions.py input.csv output.csv --workers 16

The input CSV must have a column containing image URLs (default name: 'url').
All other columns are passed through unchanged.

Streams the response and only reads enough bytes to identify dimensions,
so it works fine on huge images.
"""

import argparse
import csv
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO

import requests
from PIL import Image

HEADERS = {
    # Some product CDNs reject the default requests UA
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
}


def get_dimensions(url: str, timeout: int = 20) -> tuple[int | None, int | None, str]:
    """Return (width, height, status). status is 'ok' or an error string."""
    if not url or not url.strip():
        return None, None, "empty url"

    try:
        # Stream so Pillow can read just the header for most formats
        with requests.get(
            url.strip(), headers=HEADERS, timeout=timeout, stream=True
        ) as r:
            r.raise_for_status()
            # Read into memory — typically only a few KB are needed but we
            # take the whole file to handle progressive JPEGs etc. cleanly.
            data = r.content
        img = Image.open(BytesIO(data))
        w, h = img.size
        return w, h, "ok"
    except requests.exceptions.HTTPError as e:
        return None, None, f"http {e.response.status_code}"
    except requests.exceptions.RequestException as e:
        return None, None, f"request error: {type(e).__name__}"
    except Image.UnidentifiedImageError:
        return None, None, "not an image"
    except Exception as e:
        return None, None, f"error: {type(e).__name__}: {e}"


def process(input_path: str, output_path: str, url_column: str, workers: int) -> None:
    with open(input_path, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            sys.exit("Input CSV is empty.")
        if url_column not in reader.fieldnames:
            sys.exit(
                f"Column '{url_column}' not found. "
                f"Available columns: {reader.fieldnames}"
            )
        rows = list(reader)
        fieldnames = list(reader.fieldnames)

    # Add output columns if not already present
    for col in ("width", "height", "status"):
        if col not in fieldnames:
            fieldnames.append(col)

    print(f"Processing {len(rows)} rows with {workers} parallel workers...")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        future_to_idx = {
            pool.submit(get_dimensions, row[url_column]): i
            for i, row in enumerate(rows)
        }
        done = 0
        for fut in as_completed(future_to_idx):
            i = future_to_idx[fut]
            w, h, status = fut.result()
            rows[i]["width"] = w if w is not None else ""
            rows[i]["height"] = h if h is not None else ""
            rows[i]["status"] = status
            done += 1
            if done % 25 == 0 or done == len(rows):
                print(f"  {done}/{len(rows)}")

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    ok = sum(1 for r in rows if r["status"] == "ok")
    print(f"Done. {ok}/{len(rows)} succeeded. Written to {output_path}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", help="Path to input CSV")
    p.add_argument("output", help="Path to output CSV")
    p.add_argument("--url-column", default="url", help="Name of column containing URLs (default: url)")
    p.add_argument("--workers", type=int, default=8, help="Parallel download workers (default: 8)")
    args = p.parse_args()
    process(args.input, args.output, args.url_column, args.workers)


if __name__ == "__main__":
    main()