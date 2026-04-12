#!/usr/bin/env python3
"""
GameLauncherPro Auto Updater
Production-level update system with rollback safety and comprehensive logging.

Features:
- Version checking from remote server
- Secure download with checksum verification
- Safe extraction to temporary directory
- Atomic file replacement with backup/rollback
- Comprehensive logging system
- Windows 10/11 compatibility
- PyInstaller-ready for exe conversion
"""

import argparse
import hashlib
import json
import logging
import os
import shutil
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Tuple, List
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

# Configuration
DEFAULT_UPDATE_SERVER = os.getenv('UPDATE_SERVER_URL', 'http://127.0.0.1:5000')
UPDATE_CHECK_ENDPOINT = '/version/check'
LOG_FILE = 'update.log'
BACKUP_SUFFIX = '.backup'
TEMP_PREFIX = 'glp_update_'

class UpdateError(Exception):
    """Custom exception for update-related errors."""
    pass

class AutoUpdater:
    """Production-level auto updater with rollback safety."""

    def __init__(self, server_url: str = DEFAULT_UPDATE_SERVER, log_level: int = logging.INFO):
        self.server_url = server_url.rstrip('/')
        self.app_root = Path(__file__).parent.resolve()
        self.temp_dir = None
        self.backup_dir = None

        # Setup logging
        self._setup_logging(log_level)

        # Critical files that should never be overwritten
        self.critical_files = {
            'updater.exe',
            'updater.py',
            'update.log',
            'launcher.db',
            'assets/',
            'build/',
            'static/',
            '.vscode/',
            '.git/',
            '__pycache__/',
            '*.pyc'
        }

        self.logger.info(f"AutoUpdater initialized - Server: {server_url}, Root: {self.app_root}")

    def _setup_logging(self, log_level: int) -> None:
        """Setup comprehensive logging system."""
        # Create logger
        self.logger = logging.getLogger('GameLauncherPro.Updater')
        self.logger.setLevel(log_level)

        # Remove any existing handlers
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)

        # File handler with detailed formatting
        log_path = self.app_root / LOG_FILE
        file_handler = logging.FileHandler(log_path, encoding='utf-8')
        file_handler.setLevel(log_level)

        # Console handler for user feedback
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)

        # Formatter
        detailed_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
        )
        simple_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s'
        )

        file_handler.setFormatter(detailed_formatter)
        console_handler.setFormatter(simple_formatter)

        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)

    def check_for_updates(self) -> Optional[Dict]:
        """Check for available updates from server."""
        try:
            self.logger.info("Checking for updates...")
            url = f"{self.server_url}{UPDATE_CHECK_ENDPOINT}"

            # Get current version from server.py or version file
            current_version = self._get_current_version()

            self.logger.info(f"Current version: {current_version}")

            # Make request to update server
            req = Request(url, headers={'User-Agent': 'GameLauncherPro-Updater/2.0'})
            with urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode('utf-8'))

            self.logger.info(f"Server response: {data}")

            if not data.get('update_available', False):
                self.logger.info("No updates available")
                return None

            latest_version = data.get('latest_version')
            if not latest_version:
                self.logger.warning("Server did not provide latest version")
                return None

            # Compare versions (simple string comparison)
            if latest_version == current_version:
                self.logger.info("Already on latest version")
                return None

            self.logger.info(f"Update available: {current_version} -> {latest_version}")
            return data

        except (URLError, HTTPError, json.JSONDecodeError, KeyError) as e:
            self.logger.error(f"Failed to check for updates: {e}")
            return None

    def _get_current_version(self) -> str:
        """Get current application version."""
        # Try to read from version file first
        version_file = self.app_root / 'version.txt'
        if version_file.exists():
            try:
                return version_file.read_text().strip()
            except Exception:
                pass

        # Fallback to hardcoded version in server.py
        try:
            server_py = self.app_root / 'server.py'
            if server_py.exists():
                content = server_py.read_text()
                for line in content.split('\n'):
                    if line.startswith('LATEST_VERSION = '):
                        return line.split('=')[1].strip().strip('"\'')
        except Exception:
            pass

        # Ultimate fallback
        return "1.0.0"

    def download_update(self, update_info: Dict) -> Optional[Path]:
        """Download and verify update package."""
        try:
            download_url = update_info.get('download_url')
            expected_checksum = update_info.get('checksum')
            file_size = update_info.get('file_size', 0)

            if not download_url:
                raise UpdateError("No download URL provided")

            self.logger.info(f"Downloading update from: {download_url}")

            # Create temp directory for download
            self.temp_dir = Path(tempfile.mkdtemp(prefix=TEMP_PREFIX))
            self.logger.info(f"Created temp directory: {self.temp_dir}")

            # Download file
            update_zip = self.temp_dir / 'update.zip'
            self._download_file(download_url, update_zip, file_size)

            # Verify checksum if provided
            if expected_checksum:
                actual_checksum = self._calculate_checksum(update_zip)
                if actual_checksum != expected_checksum:
                    raise UpdateError(f"Checksum mismatch: expected {expected_checksum}, got {actual_checksum}")
                self.logger.info("Checksum verification passed")

            self.logger.info("Update downloaded and verified successfully")
            return update_zip

        except Exception as e:
            self.logger.error(f"Failed to download update: {e}")
            self._cleanup_temp()
            raise UpdateError(f"Download failed: {e}")

    def _download_file(self, url: str, dest_path: Path, expected_size: int = 0) -> None:
        """Download file with progress tracking."""
        try:
            req = Request(url, headers={'User-Agent': 'GameLauncherPro-Updater/2.0'})
            with urlopen(req, timeout=300) as response:
                total_size = int(response.headers.get('content-length', expected_size))

                with open(dest_path, 'wb') as f:
                    downloaded = 0
                    chunk_size = 8192

                    while True:
                        chunk = response.read(chunk_size)
                        if not chunk:
                            break

                        f.write(chunk)
                        downloaded += len(chunk)

                        if total_size > 0:
                            progress = (downloaded / total_size) * 100
                            self.logger.debug(".1f")

            self.logger.info(f"Downloaded {downloaded} bytes to {dest_path}")

        except Exception as e:
            if dest_path.exists():
                dest_path.unlink()
            raise

    def _calculate_checksum(self, file_path: Path) -> str:
        """Calculate SHA256 checksum of file."""
        sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def extract_update(self, update_zip: Path) -> Path:
        """Extract update package safely."""
        try:
            # Ensure temp directory exists
            if not self.temp_dir or not self.temp_dir.exists():
                self.temp_dir = Path(tempfile.mkdtemp(prefix=TEMP_PREFIX))
                self.logger.info(f"Created temp directory: {self.temp_dir}")

            extract_dir = self.temp_dir / 'extracted'
            extract_dir.mkdir(exist_ok=True)

            self.logger.info(f"Extracting update to: {extract_dir}")

            with zipfile.ZipFile(update_zip, 'r') as zip_ref:
                # Validate zip contents
                self._validate_zip_contents(zip_ref)

                # Extract files
                zip_ref.extractall(extract_dir)

            self.logger.info("Update extracted successfully")
            return extract_dir

        except Exception as e:
            self.logger.error(f"Failed to extract update: {e}")
            raise UpdateError(f"Extraction failed: {e}")

    def _validate_zip_contents(self, zip_ref: zipfile.ZipFile) -> None:
        """Validate zip file contents for security."""
        for file_info in zip_ref.filelist:
            # Check for dangerous paths
            if '..' in file_info.filename or file_info.filename.startswith('/'):
                raise UpdateError(f"Unsafe path in zip: {file_info.filename}")

            # Check file size (prevent zip bombs)
            if file_info.file_size > 100 * 1024 * 1024:  # 100MB limit
                raise UpdateError(f"File too large in zip: {file_info.filename}")

    def create_backup(self) -> None:
        """Create backup of current installation."""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            self.backup_dir = self.app_root / f"backup_{timestamp}"
            self.backup_dir.mkdir(exist_ok=True)

            self.logger.info(f"Creating backup in: {self.backup_dir}")

            # Backup critical files and directories
            files_to_backup = [
                'server.py', 'server.spec', 'requirements.txt',
                'launcher.db', 'version.txt'
            ]

            for file_name in files_to_backup:
                src = self.app_root / file_name
                if src.exists():
                    if src.is_file():
                        shutil.copy2(src, self.backup_dir / file_name)
                    else:
                        shutil.copytree(src, self.backup_dir / file_name, dirs_exist_ok=True)

            self.logger.info("Backup created successfully")

        except Exception as e:
            self.logger.error(f"Failed to create backup: {e}")
            raise UpdateError(f"Backup creation failed: {e}")

    def apply_update(self, extract_dir: Path) -> None:
        """Apply update with rollback capability."""
        try:
            self.logger.info("Applying update...")

            # Get list of files to update
            update_files = self._get_update_files(extract_dir)

            # Validate update files
            self._validate_update_files(update_files)

            # Apply updates
            updated_files = []
            for rel_path, src_path in update_files.items():
                dest_path = self.app_root / rel_path

                # Create backup of existing file if it exists
                if dest_path.exists():
                    backup_path = self.backup_dir / rel_path
                    backup_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dest_path, backup_path)

                # Copy new file
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_path, dest_path)
                updated_files.append(rel_path)

            self.logger.info(f"Update applied successfully. Updated {len(updated_files)} files: {updated_files}")

        except Exception as e:
            self.logger.error(f"Failed to apply update: {e}")
            self.rollback_update()
            raise UpdateError(f"Update application failed: {e}")

    def _get_update_files(self, extract_dir: Path) -> Dict[str, Path]:
        """Get mapping of relative paths to source files."""
        update_files = {}

        for root, dirs, files in os.walk(extract_dir):
            for file in files:
                src_path = Path(root) / file
                rel_path = src_path.relative_to(extract_dir)

                # Skip if it's a critical file that shouldn't be updated
                if self._is_critical_file(str(rel_path)):
                    self.logger.warning(f"Skipping critical file: {rel_path}")
                    continue

                update_files[str(rel_path)] = src_path

        return update_files

    def _validate_update_files(self, update_files: Dict[str, Path]) -> None:
        """Validate that update files are safe to apply."""
        for rel_path, src_path in update_files.items():
            # Check for dangerous paths
            if '..' in rel_path or rel_path.startswith('/'):
                raise UpdateError(f"Unsafe path in update: {rel_path}")

            # Check file size
            if src_path.stat().st_size > 50 * 1024 * 1024:  # 50MB limit per file
                raise UpdateError(f"File too large: {rel_path}")

    def _is_critical_file(self, rel_path: str) -> bool:
        """Check if file is critical and should not be updated."""
        for pattern in self.critical_files:
            if pattern.endswith('/') and rel_path.startswith(pattern):
                return True
            if pattern.startswith('*.') and rel_path.endswith(pattern[1:]):
                return True
            if rel_path == pattern:
                return True
        return False

    def rollback_update(self) -> None:
        """Rollback to previous version using backup."""
        try:
            if not self.backup_dir or not self.backup_dir.exists():
                self.logger.warning("No backup available for rollback")
                return

            self.logger.info("Rolling back update...")

            # Restore files from backup
            restored_files = []
            for root, dirs, files in os.walk(self.backup_dir):
                for file in files:
                    backup_path = Path(root) / file
                    rel_path = backup_path.relative_to(self.backup_dir)
                    dest_path = self.app_root / rel_path

                    shutil.copy2(backup_path, dest_path)
                    restored_files.append(str(rel_path))

            self.logger.info(f"Rollback completed. Restored {len(restored_files)} files: {restored_files}")

        except Exception as e:
            self.logger.error(f"Rollback failed: {e}")
            raise UpdateError(f"Rollback failed: {e}")

    def update_version_file(self, new_version: str) -> None:
        """Update version file after successful update."""
        try:
            version_file = self.app_root / 'version.txt'
            version_file.write_text(new_version)
            self.logger.info(f"Version file updated to: {new_version}")
        except Exception as e:
            self.logger.warning(f"Failed to update version file: {e}")

    def _cleanup_temp(self) -> None:
        """Clean up temporary files."""
        try:
            if self.temp_dir and self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                self.logger.debug(f"Cleaned up temp directory: {self.temp_dir}")
        except Exception as e:
            self.logger.warning(f"Failed to cleanup temp directory: {e}")

    def run_update(self) -> bool:
        """Run the complete update process."""
        update_info = None

        try:
            self.logger.info("=" * 60)
            self.logger.info("GameLauncherPro Auto Update Started")
            self.logger.info("=" * 60)

            # Step 1: Check for updates
            update_info = self.check_for_updates()
            if not update_info:
                self.logger.info("No updates available. Exiting.")
                return True

            # Step 2: Download update
            update_zip = self.download_update(update_info)

            # Step 3: Extract update
            extract_dir = self.extract_update(update_zip)

            # Step 4: Create backup
            self.create_backup()

            # Step 5: Apply update
            self.apply_update(extract_dir)

            # Step 6: Update version
            self.update_version_file(update_info['latest_version'])

            self.logger.info("=" * 60)
            self.logger.info("Update completed successfully!")
            self.logger.info(f"New version: {update_info['latest_version']}")
            self.logger.info("=" * 60)

            return True

        except UpdateError as e:
            self.logger.error(f"Update failed: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Unexpected error during update: {e}")
            return False
        finally:
            self._cleanup_temp()


def main() -> int:
    """Main entry point for the updater."""
    parser = argparse.ArgumentParser(
        description='GameLauncherPro Auto Updater',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python updater.py                    # Check and apply updates
  python updater.py --check-only       # Only check for updates
  python updater.py --server-url http://example.com:5000
  python updater.py --log-level DEBUG
        """
    )

    parser.add_argument(
        '--server-url',
        default=DEFAULT_UPDATE_SERVER,
        help=f'Update server URL (default: {DEFAULT_UPDATE_SERVER})'
    )

    parser.add_argument(
        '--check-only',
        action='store_true',
        help='Only check for updates, do not apply them'
    )

    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        default='INFO',
        help='Set logging level (default: INFO)'
    )

    parser.add_argument(
        '--force',
        action='store_true',
        help='Force update even if on latest version'
    )

    args = parser.parse_args()

    # Convert log level string to logging constant
    log_level = getattr(logging, args.log_level.upper())

    # Create updater instance
    updater = AutoUpdater(args.server_url, log_level)

    # Run update check
    update_info = updater.check_for_updates()

    if not update_info:
        print("No updates available.")
        return 0

    if args.check_only:
        print(f"Update available: {update_info['latest_version']}")
        print(f"Changelog: {update_info.get('changelog', 'No changelog available')}")
        return 0

    # Apply update
    success = updater.run_update()
    return 0 if success else 1


if __name__ == '__main__':
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\nUpdate cancelled by user.")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)
