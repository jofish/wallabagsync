# wallabagsync

A Python script that downloads all entries from your Wallabag account as complete, offline-viewable HTML files using SingleFile. Perfect for creating a permanent archive of your saved articles.

## Features

- **Complete Downloads**: Uses [SingleFile](https://github.com/gildas-lormeau/single-file-cli) to save entire web pages with images, CSS, and JavaScript
- **Smart Resume**: Resume from any point if interrupted (`--resume N`)
- **Automatic Retries**: Tries up to 5 times for transient browser errors
- **Defunct Tracking**: Automatically tags permanently failing URLs as `#defunct` in Wallabag and skips them on future runs
- **Duplicate Detection**: Skips files that already exist locally
- **Date-based Filenames**: Names files as `YYYY-MM-DD_Title.html` for easy sorting
- **Progress Tracking**: Shows current position (e.g., "Processing 1234/7000")

## Requirements

- Python 3.6+
- [SingleFile CLI](https://github.com/gildas-lormeau/single-file-cli)
- Google Chrome (You can try with other browsers; I found Chrome worked better than Firefox, but I don't really understand why.)
- A Wallabag account with API access

## Installation

### 1. Clone this repository
```bash
git clone https://github.com/yourusername/wallabag-downloader.git
cd wallabag-downloader
```

### 2. Install Python dependencies
```bash
pip install requests
```

### 3. Install SingleFile CLI
```
# I recommend you install via npm. It seems to be more reliable that way.
npm install -g single-file-cli
#or
# Download from https://github.com/gildas-lormeau/single-file-cli/releases
bash
mkdir single-file-cli
cd single-file-cli
```

### 4. Get Wallabag API credentials

1. Log into your Wallabag instance
2. Go to **Settings → API clients management**
3. Click **Create a new client**
4. Save the Client ID and Client Secret

## Configuration

On first run, the script creates `wallabag_config.json`. Edit it with your details:
```json
{
  "wallabag_url": "https://your-wallabag-instance.com",
  "client_id": "your_client_id",
  "client_secret": "your_client_secret",
  "username": "your_username",
  "password": "your_password",
  "output_directory": "wallabag_downloads"
}
```

## Usage

### Basic Commands
```bash
# Test SingleFile setup. Mainly makes sure your singlefile instance is working.
python3 wallabag_downloader.py --test-only

# Download all entries. This is the default way to run it.
python3 wallabag_downloader.py 

# Resume from entry 2000
python3 wallabag_downloader.py --resume 2000

# Skip the test and start downloading immediately
python3 wallabag_downloader.py --skip-test

# Dry run (see what would be downloaded without downloading)
python3 wallabag_downloader.py --dry-run
```

### Command Line Options

| Option | Description |
|--------|-------------|
| `--test-only` | Only test SingleFile, don't download entries |
| `--resume N` | Resume from entry N (skip first N entries) |
| `--skip-test` | Skip SingleFile test and start downloading |
| `--dry-run` | Preview what would happen without downloading |
| `--config FILE` | Use alternate config file |

## How It Works

1. **Loads all entries** from Wallabag via API (paginated)
2. **Checks for `#defunct` tag** - skips entries previously marked as defunct
3. **Checks if file exists** - skips if already downloaded
4. **Downloads with SingleFile** - creates complete offline HTML file
5. **Retries on failure** - up to 5 attempts for transient errors
6. **Tags as defunct** - if all 5 attempts fail, tags entry with `#defunct` in Wallabag
7. **Continues to next** entry

## Defunct Tagging

When an entry fails to download after 5 attempts, the script:
- Tags it as `#defunct` in your Wallabag account
- Future runs automatically skip entries tagged `#defunct`
- Saves time by not retrying permanently broken URLs

You can manually remove the `#defunct` tag in Wallabag if you want to retry an entry.

## File Naming

Files are named: `YYYY-MM-DD_Article_Title.html`

For example:
```
2024-01-15_How_to_Build_a_Robot.html
2024-02-03_Introduction_to_Python.html
```

## Estimated Download Size

Based on testing with 7,000 entries:
- **Average file size**: ~2.25 MB per entry
- **Total size for 7,000 entries**: ~15-16 GB
- **Download time**: ~5-6 hours (with 3-second delay between downloads)

## Troubleshooting

### "SingleFile CLI not found"
Make sure SingleFile is installed in the `./single-file-cli/` subdirectory or globally via npm.

### "Execution context not found" errors
These are transient browser errors. The script automatically retries up to 5 times. Most succeed on retry 2 or 3.
You may find that stopping and restarting (with the --resume option), and cleaning out all the crud processes that Google Chrome has left behind will help here.

### Chrome crashes frequently
- Close other Chrome instances
- Free up system memory
- Increase the delay between downloads (edit `time.sleep(3)` to a higher value)

### Access token expired
The script automatically renews expired tokens. If you see persistent authentication errors, verify your credentials in `wallabag_config.json`.

## Output

The script creates:
- **HTML files** in the output directory (default: `wallabag_downloads/`)
- **Log file**: `wallabag_downloader.log` with detailed progress
- **Console output** showing real-time progress

## Performance Tips

- **Run overnight** for large collections (7,000 entries ≈ 8 hours)
- **Use `--resume`** if interrupted - the script picks up where it left off
- **Monitor disk space** - ensure you have 20+ GB free for large archives
- **Check defunct entries** periodically in Wallabag to clean up broken URLs

## License

MIT License - feel free to modify and reuse

## Contributing

Issues and pull requests welcome!

## Credits

- [SingleFile](https://github.com/gildas-lormeau/single-file-cli) by Gildas Lormeau
- [Wallabag](https://www.wallabag.it/) - the self-hosted read-it-later app
