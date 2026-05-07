# image-dimensions

A small Python script that reads image URLs from a CSV, fetches each image, and writes a new CSV with the pixel `width` and `height` added.

Built for product-catalogue work where you need to audit image sizes across a large list of URLs (e.g. Magento product exports, Google Shopping feeds).

## Features

- Reads any CSV with a URL column — passes all other columns through unchanged
- Parallel downloads via `ThreadPoolExecutor` (default 8 workers, configurable)
- Sends a real browser `User-Agent` so most CDNs don't block requests
- Per-row `status` column so failures are visible without crashing the whole run
- Handles HTTP errors, non-image responses, and timeouts gracefully

## Requirements

- Python 3.10+
- `requests`
- `Pillow`

```bash
pip install requests Pillow
```

## Usage

```bash
python image_dimensions.py input.csv output.csv
```

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--url-column` | `url` | Name of the column containing image URLs |
| `--workers` | `8` | Number of parallel download workers |

### Examples

Default — input has a column called `url`:

```bash
python image_dimensions.py products.csv products_with_dims.csv
```

Different column name:

```bash
python image_dimensions.py products.csv products_with_dims.csv --url-column image_url
```

More parallelism for large jobs on a fast connection:

```bash
python image_dimensions.py products.csv products_with_dims.csv --workers 16
```

## Input format

Any CSV with a header row and a column containing image URLs. Example:

```csv
id,url
BBC Logo,https://en.wikipedia.org/wiki/Logo_of_the_BBC#/media/File:BBC_logo_(pre97).svg
```

## Output format

The original columns plus three new ones:

| Column | Description |
|--------|-------------|
| `width` | Image width in pixels (blank on failure) |
| `height` | Image height in pixels (blank on failure) |
| `status` | `ok` on success, otherwise an error description |

Example:

```csv
id,url,width,height,status
BBC Logo,https://en.wikipedia.org/wiki/Logo_of_the_BBC#/media/File:BBC_logo_(pre97).svg,1200,1200,ok
```

### Possible status values

- `ok` — dimensions read successfully
- `http 404`, `http 403`, etc. — server returned an error
- `request error: Timeout` / `ConnectionError` — network problem
- `not an image` — URL returned something Pillow couldn't decode
- `empty url` — blank cell in the input
- `error: <type>: <message>` — anything else

## Notes

- Each image is downloaded fully into memory before Pillow reads its dimensions. This is the most reliable approach across formats (including progressive JPEGs).
- If the target CDN starts throttling, drop `--workers` to `4` or lower.
- For internal infrastructure, consider giving ops a heads-up before running across thousands of URLs so traffic isn't mistaken for scraping.

## Licence

MIT