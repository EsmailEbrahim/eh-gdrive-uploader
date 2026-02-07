# Changelog

All notable changes to this project will be documented in this file.

## [1.1.1] - 2026-02-07
### Fixed
- Fixed directory detection for download output paths (e.g., `./downloads/`)
- Fixed Google Workspace file export (Docs, Sheets, Slides now export to .docx, .xlsx, .pptx)
- Added `__main__.py` for `python -m eh_gdrive_uploader` support
- Improved error messages for non-downloadable files

## [1.1.0] - 2026-02-07
### Added
- Download files from Google Drive by file ID
- Search files in Google Drive by name
- Progress indicator for downloads
- Overwrite protection for existing files
- Short flags: `-l` for list, `-s` for search, `-v` for version

### Changed
- Improved file listing with better formatting
- Enhanced help text with download examples

## [1.0.0] - 2026-02-05
### Added
- Initial release
- Cross-platform support (Windows, Ubuntu, macOS)
- OAuth2 authentication with token persistence
- Upload to specific Drive folders
- File renaming on upload
- Resumable uploads for large files
- CLI interface with argparse
