#!/usr/bin/env python3
"""
Wallabag Content Downloader

This script loads all entries from Wallabag and downloads the original web content 
using SingleFile to save complete offline copies locally.
Requires: requests library (pip install requests) and single-file-cli
"""

import requests
import json
import time
import os
import argparse
import subprocess
from datetime import datetime, timezone
from pathlib import Path
import re
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('wallabag_downloader.log'),
        logging.StreamHandler()
    ]
)

class WallabagDownloader:
    def __init__(self, config_file='wallabag_config.json'):
        """Initialize the Wallabag downloader with configuration."""
        self.config = self.load_config(config_file)
        self.access_token = None
        self.output_dir = Path(self.config.get('output_directory', 'wallabag_downloads'))
        self.output_dir.mkdir(exist_ok=True)
        
        # Check if SingleFile is available
        self.singlefile_available = self.check_singlefile()
        
    def load_config(self, config_file):
        """Load configuration from JSON file."""
        try:
            with open(config_file, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            # Create example config file
            example_config = {
                "wallabag_url": "https://your-wallabag-instance.com",
                "client_id": "your_client_id",
                "client_secret": "your_client_secret", 
                "username": "your_username",
                "password": "your_password",
                "output_directory": "wallabag_downloads"
            }
            with open(config_file, 'w') as f:
                json.dump(example_config, f, indent=2)
            
            print(f"Created example config file: {config_file}")
            print("Please edit it with your Wallabag credentials and settings.")
            exit(1)
    
    def check_singlefile(self):
        """Check if SingleFile CLI is available."""
        try:
            result = subprocess.run(['./single-file-cli/single-file', '--version'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                logging.info(f"SingleFile found: {result.stdout.strip()}")
                return True
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        logging.error("SingleFile CLI not found at ./single-file-cli/single-file")
        return False
    
    def get_access_token(self):
        """Get access token from Wallabag API."""
        token_url = f"{self.config['wallabag_url']}/oauth/v2/token"
        
        token_data = {
            'grant_type': 'password',
            'client_id': self.config['client_id'],
            'client_secret': self.config['client_secret'],
            'username': self.config['username'],
            'password': self.config['password']
        }
        
        try:
            response = requests.post(token_url, data=token_data)
            response.raise_for_status()
            
            token_info = response.json()
            self.access_token = token_info['access_token']
            logging.info("Successfully obtained access token")
            return True
            
        except requests.exceptions.RequestException as e:
            logging.error(f"Failed to get access token: {e}")
            return False
    
    def make_authenticated_request(self, method, url, **kwargs):
        """Make an authenticated request with automatic token renewal."""
        max_retries = 2
        
        for attempt in range(max_retries):
            if not self.access_token:
                if not self.get_access_token():
                    return None
            
            # Add authorization header
            headers = kwargs.get('headers', {})
            headers['Authorization'] = f'Bearer {self.access_token}'
            kwargs['headers'] = headers
            
            try:
                response = requests.request(method, url, **kwargs)
                
                # Check for token expiration
                if response.status_code == 401:
                    try:
                        error_data = response.json()
                        if (error_data.get('error') == 'invalid_grant' and 
                            'expired' in error_data.get('error_description', '').lower()):
                            logging.info("Access token expired, attempting to renew...")
                            self.access_token = None  # Clear expired token
                            if attempt < max_retries - 1:  # Don't retry on last attempt
                                continue
                    except:
                        pass
                
                response.raise_for_status()
                return response
                
            except requests.exceptions.RequestException as e:
                if attempt == max_retries - 1:  # Last attempt
                    logging.error(f"Request failed after {max_retries} attempts: {e}")
                    return None
                else:
                    logging.warning(f"Request failed (attempt {attempt + 1}), retrying...")
                    time.sleep(1)
        
        return None
    
    def get_all_entries(self):
        """Get ALL entries from Wallabag API by paginating through all pages."""
        all_entries = []
        page = 1
        per_page = 100
        
        logging.info("Loading all entries from Wallabag...")
        
        while True:
            entries_url = f"{self.config['wallabag_url']}/api/entries"
            params = {
                'page': page,
                'perPage': per_page,
                'order': 'desc',
                'sort': 'created'
            }
            
            response = self.make_authenticated_request('GET', entries_url, params=params)
            if not response:
                logging.error("Failed to get entries")
                break
            
            try:
                data = response.json()
                entries = data.get('_embedded', {}).get('items', [])
                
                if not entries:
                    # No more entries
                    break
                
                all_entries.extend(entries)
                logging.info(f"Loaded page {page}: {len(entries)} entries (total: {len(all_entries)})")
                
                # Check if we've reached the end
                total = data.get('total', 0)
                if len(all_entries) >= total:
                    break
                
                page += 1
                
            except Exception as e:
                logging.error(f"Failed to parse entries response: {e}")
                break
        
        logging.info(f"Total entries loaded: {len(all_entries)}")
        return all_entries
    
    def sanitize_filename(self, filename):
        """Sanitize filename for safe file system usage."""
        # Remove or replace problematic characters
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        filename = filename.strip()
        
        # Limit length
        if len(filename) > 200:
            filename = filename[:200]
        
        return filename or "untitled"
    
    def test_singlefile(self, test_url="https://en.wikipedia.org/wiki/Jofish_Kaye"):
        """Test SingleFile with a single URL to verify it's working."""
        if not self.singlefile_available:
            logging.error("SingleFile is not available. Cannot run test.")
            return False
        
        logging.info(f"Testing SingleFile with URL: {test_url}")
        
        # Create test filename
        test_filename = "test_singlefile_download.html"
        test_filepath = self.output_dir / test_filename
        
        # Remove existing test file if it exists
        if test_filepath.exists():
            test_filepath.unlink()
            logging.info("Removed existing test file")
        
        # Use the regular download function - no duplicate code!
        success = self.download_with_singlefile(test_url, test_filepath)
        
        if success:
            logging.info(f"✓ SingleFile test SUCCESSFUL!")
            logging.info(f"✓ SingleFile is working correctly")
            return True
        else:
            logging.error("✗ SingleFile test FAILED!")
            logging.error("✗ Please check SingleFile installation and browser availability")
            return False

    def add_tag_to_entry(self, entry_id, tag):
        """Add a tag to a Wallabag entry."""
        tag_url = f"{self.config['wallabag_url']}/api/entries/{entry_id}/tags"
        headers = {'Content-Type': 'application/json'}
        data = {'tags': [tag]}
        
        response = self.make_authenticated_request('POST', tag_url, headers=headers, json=data)
        if response:
            logging.info(f"Tagged entry {entry_id} with '{tag}'")
            return True
        else:
            logging.warning(f"Failed to tag entry {entry_id}")
            return False
            
    def download_with_singlefile(self, url, output_path, entry_id=None, max_retries=5):
        """Download a web page using SingleFile with Chrome."""
        if not self.singlefile_available:
            logging.error("SingleFile not available")
            return False

        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    logging.info(f"Retry attempt {attempt + 1}/{max_retries}")
                
                command = [
                    './single-file-cli/single-file',
                    '--output-directory', str(self.output_dir),
                    '--filename-template', output_path.name,
                    '--browser-executable-path', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
                    '--browser-args', '["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]',
                    url
                ]

                if attempt == 0:
                    logging.info(f"Command: {' '.join(command)}")
                
                result = subprocess.run(
                    command, 
                    capture_output=True, 
                    text=True, 
                    timeout=120
                )
                
                if result.returncode == 0 and output_path.exists():
                    file_size = output_path.stat().st_size
                    logging.info(f"✓ Downloaded: {output_path.name} ({file_size:,} bytes)")
                    return True
                else:
                    error_msg = result.stderr.strip() if result.stderr else 'Unknown error'
                    
                    # If not last attempt, always retry
                    if attempt < max_retries - 1:
                        logging.warning(f"Failed (attempt {attempt + 1}/{max_retries}), retrying in 5s: {error_msg}")
                        time.sleep(5)
                        continue
                    else:
                        # Last attempt failed
                        logging.error(f"✗ Failed after {max_retries} attempts: {error_msg}")
                        
            except subprocess.TimeoutExpired:
                if attempt < max_retries - 1:
                    logging.warning(f"Timeout (attempt {attempt + 1}/{max_retries}), retrying in 5s")
                    time.sleep(5)
                    continue
                else:
                    logging.error(f"✗ Timeout after {max_retries} attempts: {url}")
                    
            except Exception as e:
                if attempt < max_retries - 1:
                    logging.warning(f"Error (attempt {attempt + 1}/{max_retries}), retrying in 5s: {e}")
                    time.sleep(5)
                    continue
                else:
                    logging.error(f"✗ Error after {max_retries} attempts: {e}")
        
        # Only tag as defunct AFTER all retries exhausted
        if entry_id:
            logging.info(f"Tagging entry {entry_id} as #defunct after {max_retries} failed attempts")
            self.add_tag_to_entry(entry_id, 'defunct')
        
        return False

    def download_all_entries(self, dry_run=False, test_first=True, resume_from=0):
        """Download all entries from Wallabag using SingleFile."""
        
        # Test SingleFile first if requested
        if test_first and not dry_run and resume_from == 0:
            logging.info("Running SingleFile test before processing all entries...")
            if not self.test_singlefile():
                logging.error("SingleFile test failed. Aborting bulk download.")
                logging.error("Fix SingleFile issues before proceeding with full download.")
                return False
            logging.info("SingleFile test passed! Proceeding with full download...\n")
        
        if not self.singlefile_available and not dry_run:
            logging.error("SingleFile is required for downloading. Install single-file-cli in subdirectory.")
            return False
        
        # Get all entries from Wallabag
        entries = self.get_all_entries()
        if not entries:
            logging.info("No entries found")
            return True
        
        downloaded_count = 0
        error_count = 0
        skipped_count = 0
        defunct_count = 0
        
        # Handle resume
        if resume_from > 0:
            if resume_from >= len(entries):
                logging.error(f"Resume position {resume_from} is beyond total entries {len(entries)}")
                return False
            logging.info(f"Resuming from entry {resume_from + 1} of {len(entries)}")
            logging.info(f"Skipping first {resume_from} entries")
        
        logging.info(f"Starting download of {len(entries)} entries...")
        if dry_run:
            logging.info("DRY RUN MODE - no files will be downloaded")
        
        for i, entry in enumerate(entries, 1):
            # Skip entries before resume point
            if i <= resume_from:
                continue
            
            entry_id = entry.get('id')
            title = entry.get('title', 'Untitled')
            url = entry.get('url', '')
            created_at = entry.get('created_at', '')
            tags = entry.get('tags', [])
            
            # Check if entry is tagged as defunct
            tag_names = [tag.get('label', '').lower() for tag in tags]
            if 'defunct' in tag_names:
                logging.info(f"Skipping defunct entry ({i}/{len(entries)}): {title}")
                defunct_count += 1
                continue
            
            if not url:
                logging.warning(f"Entry {entry_id} has no URL, skipping")
                skipped_count += 1
                continue
            
            # Create filename with proper date parsing
            try:
                if created_at:
                    # Fix timezone format: convert -0800 to -08:00 for Python's fromisoformat
                    created_at_fixed = re.sub(r'([+-]\d{2})(\d{2})$', r'\1:\2', created_at)
                    created_dt = datetime.fromisoformat(created_at_fixed)
                    date_prefix = created_dt.strftime('%Y-%m-%d')
                else:
                    date_prefix = 'unknown-date'
            except Exception as e:
                date_prefix = 'unknown-date'
                logging.warning(f"Could not parse date '{created_at}': {e}")
            
            filename = f"{date_prefix}_{self.sanitize_filename(title)}.html"
            filepath = self.output_dir / filename
            
            # Check if file already exists
            if filepath.exists():
                logging.info(f"File already exists, skipping ({i}/{len(entries)}): {filename}")
                skipped_count += 1
                continue
            
            logging.info(f"Processing ({i}/{len(entries)}): {title}")
            logging.info(f"URL: {url}")
            
            if not dry_run:
                # Download with SingleFile, passing entry_id for tagging
                success = self.download_with_singlefile(url, filepath, entry_id=entry_id)
                
                if success:
                    downloaded_count += 1
                else:
                    error_count += 1
                
                # Add delay between downloads to be respectful
                time.sleep(3)
            else:
                downloaded_count += 1
        
        logging.info(f"Download completed:")
        logging.info(f"  Downloaded: {downloaded_count}")
        logging.info(f"  Already existed: {skipped_count}")
        logging.info(f"  Defunct (skipped): {defunct_count}")
        logging.info(f"  Errors: {error_count}")
        logging.info(f"  Total processed: {len(entries)}")
        
        return True

def main():
    """Main function with command line argument support."""
    parser = argparse.ArgumentParser(description='Wallabag Content Downloader')
    parser.add_argument('--dry-run', action='store_true', help='Preview what would be downloaded without actually downloading')
    parser.add_argument('--config', metavar='FILE', default='wallabag_config.json', help='Config file path')
    parser.add_argument('--test-only', action='store_true', help='Only run SingleFile test, do not download all entries')
    parser.add_argument('--skip-test', action='store_true', help='Skip SingleFile test and go straight to downloading')
    parser.add_argument('--resume', type=int, default=0, metavar='N', help='Resume from entry N (skip first N entries)')
    
    args = parser.parse_args()
    
    downloader = WallabagDownloader(args.config)
    
    if args.test_only:
        # Only run the test
        downloader.test_singlefile()
    else:
        # Run full download (with or without test)
        test_first = not args.skip_test
        downloader.download_all_entries(dry_run=args.dry_run, test_first=test_first, resume_from=args.resume)

if __name__ == "__main__":
    main()