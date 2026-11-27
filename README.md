# URL Shortener

Convert long URLs into short links with click statistics. Data is stored in `links.json` next to the code. Use it from the
command line or from the web app below.

## Web app

```bash
cd url-shortener
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web app covers shortening URLs (with an optional custom code), copying the short link, and viewing click statistics per link. Set
the `PORT` environment variable to run on a different port.

## Requirements

- Python 3.12+
- Flask (for the web app only; see `requirements.txt`)

## Command line

```bash
cd url-shortener
python3 shortener.py --help
```

## Commands

### Add a record

```bash
python3 shortener.py add --url https://example.com/a/very/long/url --title "Example"
```

### List records

```bash
python3 shortener.py list
python3 shortener.py list --search "keyword"
python3 shortener.py shorten https://example.com/page --code mypage
python3 shortener.py top
```

### Show one record

```bash
python3 shortener.py show 1
```

### Edit a record

```bash
python3 shortener.py edit 1 --title "New title"
```

### Delete a record

```bash
python3 shortener.py delete 1
```

### Statistics

```bash
python3 shortener.py stats
```

### Shorten and stats

```bash
python3 shortener.py shorten https://example.com/a/long/url
python3 shortener.py shorten https://example.com/page --code mypage --title "My page"
python3 shortener.py top
```


## Data

Records are saved in `links.json` in this folder. Each record has an id,
the fields listed above, and a creation date. The file ships with a
small set of clearly-labelled demo records so the interface is not
empty on first run; delete them from the web UI or with
`python3 shortener.py delete <id>` to start fresh.
