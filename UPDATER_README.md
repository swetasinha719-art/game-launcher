# GameLauncherPro Auto Updater

A production-level auto update system for Python applications with rollback safety and comprehensive logging.

## Features

- **Version Checking**: Automatically checks for updates from remote server
- **Secure Downloads**: Downloads update packages with checksum verification
- **Safe Extraction**: Extracts updates to temporary directories with validation
- **Atomic Updates**: Replaces files atomically with backup/rollback capability
- **Comprehensive Logging**: Detailed logging to `update.log` for troubleshooting
- **Rollback Safety**: Automatic rollback to previous version if update fails
- **Windows 10/11 Compatible**: Built specifically for Windows environments
- **PyInstaller Ready**: Can be packaged into standalone executables

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Version Check │ -> │   Download ZIP  │ -> │   Extract to    │
│   (version.json)│    │   (checksum)    │    │   Temp Dir      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         v                       v                       v
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Create Backup │ -> │   Apply Update  │ -> │   Update        │
│   (timestamped) │    │   (atomic)      │    │   version.txt    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## File Structure

```
game-launcher/
├── updater.py              # Main updater script
├── updater.exe             # Compiled executable (PyInstaller)
├── version.txt             # Current version tracking
├── update.log              # Update operation logs
├── updates/                # Update package storage
│   └── update.zip         # Update package
├── backup_YYYYMMDD_HHMMSS/ # Automatic backups
└── version.json           # Version metadata (server-side)
```

## Usage

### Command Line

```bash
# Check for updates only
python updater.py --check-only

# Apply updates automatically
python updater.py

# Use custom server
python updater.py --server-url https://updates.example.com

# Debug logging
python updater.py --log-level DEBUG
```

### Programmatic Usage

```python
from updater import AutoUpdater

# Create updater instance
updater = AutoUpdater(server_url="https://your-server.com")

# Check for updates
update_info = updater.check_for_updates()
if update_info:
    print(f"Update available: {update_info['latest_version']}")

    # Apply update
    success = updater.run_update()
    if success:
        print("Update completed successfully!")
    else:
        print("Update failed!")
```

### Using the Executable

```bash
# Run the compiled updater
./updater.exe

# Check only
./updater.exe --check-only
```

## Configuration

### Environment Variables

- `UPDATE_SERVER_URL`: Update server URL (default: http://127.0.0.1:5000)
- `UPDATE_CHECK_ENDPOINT`: Version check endpoint (default: /version/check)

### Server API

The updater expects the server to provide version information at `/version/check`:

```json
{
  "update_available": true,
  "current_version": "2.0.0",
  "latest_version": "2.1.0",
  "download_url": "https://server.com/updates/update.zip",
  "checksum": "sha256_hash_here",
  "file_size": 10485760,
  "changelog": "Bug fixes and improvements",
  "force_update": false
}
```

## Building the Executable

### Using PyInstaller

```bash
# Install PyInstaller
pip install pyinstaller

# Build updater executable
pyinstaller --onefile --name updater updater.py

# The executable will be in dist/updater.exe
```

### Using build.bat

```bash
# Run the build script
./build.bat
```

## Safety Features

### Critical File Protection

The updater protects critical files from being overwritten:

- `updater.exe`, `updater.py`
- `update.log`
- `launcher.db` (database)
- `assets/`, `static/`, `build/` directories
- `.vscode/`, `.git/` directories

### Backup System

- Automatic timestamped backups before updates
- Backup location: `backup_YYYYMMDD_HHMMSS/`
- Manual rollback capability

### Validation

- ZIP file content validation (no dangerous paths)
- File size limits (50MB per file, 100MB total)
- SHA256 checksum verification
- Version comparison logic

## Logging

All operations are logged to `update.log` with the following levels:

- **INFO**: Normal operations and progress
- **WARNING**: Non-critical issues
- **ERROR**: Failures that may require attention
- **DEBUG**: Detailed debugging information

### Log Format

```
2026-04-11 22:21:50,419 - INFO - Checking for updates...
2026-04-11 22:21:52,618 - ERROR - Failed to check for updates: Connection refused
```

## Error Handling

The updater handles various failure scenarios:

- **Network failures**: Retries and graceful degradation
- **Checksum mismatches**: Prevents corrupted updates
- **Extraction failures**: Safe cleanup and rollback
- **File replacement failures**: Automatic rollback to backup
- **Permission issues**: Clear error messages

## Rollback Procedure

If an update fails, the system automatically:

1. Logs the failure reason
2. Restores files from backup
3. Cleans up temporary files
4. Updates logs with rollback details

Manual rollback can be performed by:
1. Stopping the application
2. Copying files from backup directory
3. Restarting the application

## Server Integration

### Flask Server Setup

Add these routes to your Flask server:

```python
@app.route("/version/check")
def check_version():
    # Return version information
    return jsonify({
        "update_available": True,
        "current_version": "2.0.0",
        "latest_version": "2.1.0",
        "download_url": "http://server/updates/update.zip",
        "checksum": "sha256_hash",
        "file_size": 12345,
        "changelog": "Update description"
    })

@app.route("/updates/<filename>")
def serve_update(filename):
    # Serve update files
    return send_from_directory("updates", filename, as_attachment=True)
```

### Version File Management

Keep `version.json` updated with latest version info:

```json
{
  "version": "2.1.0",
  "download_url": "http://server/updates/update.zip",
  "checksum": "sha256_hash_here",
  "file_size": 10485760,
  "changelog": "Release notes",
  "force_update": false,
  "min_version_required": "2.0.0"
}
```

## Testing

### Unit Tests

```bash
# Run the test script
python test_updater.py
```

### Integration Testing

1. Start your Flask server
2. Update `version.json` with new version
3. Place update.zip in `updates/` directory
4. Run updater: `python updater.py`
5. Verify update was applied
6. Check logs in `update.log`

## Troubleshooting

### Common Issues

**"No connection could be made"**
- Ensure server is running and accessible
- Check firewall settings
- Verify server URL configuration

**"Checksum mismatch"**
- Update package may be corrupted
- Regenerate update.zip and checksum
- Update version.json with correct checksum

**"Permission denied"**
- Run as administrator or with proper permissions
- Check file permissions on update directory

**"Update failed - rolling back"**
- Check update.log for detailed error
- Verify backup was created
- Manual rollback may be needed

### Debug Mode

Enable debug logging for detailed troubleshooting:

```bash
python updater.py --log-level DEBUG
```

## Security Considerations

- Always verify checksums before applying updates
- Use HTTPS for update server communication
- Validate update package contents
- Keep backup files secure
- Regularly audit update logs

## Performance

- Downloads use streaming for large files
- Temporary files are cleaned up automatically
- Backup creation is optimized
- Logging is buffered for performance

## Compatibility

- **Python**: 3.8+
- **Windows**: 10, 11
- **PyInstaller**: 4.0+
- **Server**: Any HTTP server providing JSON API

---

**Version**: 2.0.0
**Last Updated**: April 11, 2026