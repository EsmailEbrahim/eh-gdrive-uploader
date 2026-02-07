#!/usr/bin/env python3
"""
EH Google Drive Uploader - Cross-platform CLI tool
Upload and download files to/from Google Drive with OAuth2 authentication
"""

import os
import sys
import pickle
import argparse
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from googleapiclient.errors import HttpError

# Configuration
SCOPES = ['https://www.googleapis.com/auth/drive']
CONFIG_DIR = Path.home() / '.gdrive_uploader'
TOKEN_FILE = CONFIG_DIR / 'token.pickle'
CREDENTIALS_FILE = CONFIG_DIR / 'credentials.json'
VERSION = '1.1.1'

# Google Workspace MIME types that need export
GOOGLE_WORKSPACE_TYPES = {
    'application/vnd.google-apps.document': ('application/vnd.openxmlformats-officedocument.wordprocessingml.document', '.docx'),
    'application/vnd.google-apps.spreadsheet': ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '.xlsx'),
    'application/vnd.google-apps.presentation': ('application/vnd.openxmlformats-officedocument.presentationml.presentation', '.pptx'),
    'application/vnd.google-apps.drawing': ('image/png', '.png'),
}


def ensure_config_dir():
    """Create config directory if it doesn't exist."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def get_credentials():
    """Authenticate and return credentials."""
    creds = None
    
    # Load existing token
    if TOKEN_FILE.exists():
        with open(TOKEN_FILE, 'rb') as token:
            creds = pickle.load(token)
    
    # Refresh or create new credentials
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                print(f"❌ Error: credentials.json not found at {CREDENTIALS_FILE}")
                print("\n📋 Setup Instructions:")
                print("1. Go to https://console.cloud.google.com/")
                print("2. Create a new project or select existing one")
                print("3. Enable Google Drive API")
                print("4. Create OAuth 2.0 credentials (Desktop application)")
                print("5. Download client configuration and save as:")
                print(f"   {CREDENTIALS_FILE}")
                sys.exit(1)
            
            try:
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(CREDENTIALS_FILE), SCOPES)
                creds = flow.run_local_server(port=0)
            except Exception as e:
                if "access_denied" in str(e) or "403" in str(e):
                    print("\n" + "="*60)
                    print("❌ GOOGLE ACCESS DENIED")
                    print("="*60)
                    print("\nThis app is in 'Testing' mode. You need to:")
                    print("1. Go to https://console.cloud.google.com/")
                    print("2. Select your project")
                    print("3. APIs & Services → OAuth consent screen")
                    print("4. Under 'Test users', click 'Add users'")
                    print(f"   Add your Gmail address")
                    print("\nThen run this script again.")
                    print("="*60)
                    sys.exit(1)
                raise
            
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)
    
    return creds


def get_drive_service():
    """Build and return Drive service."""
    creds = get_credentials()
    return build('drive', 'v3', credentials=creds, static_discovery=False)


def upload_file(service, file_path, folder_id=None, rename=None):
    """
    Upload a single file to Google Drive.
    
    Args:
        service: Google Drive service instance
        file_path: Path to file to upload
        folder_id: Optional folder ID to upload into
        rename: Optional new name for the file
    
    Returns:
        dict: Uploaded file metadata
    """
    file_path = Path(file_path)
    
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    file_metadata = {'name': rename or file_path.name}
    
    if folder_id:
        file_metadata['parents'] = [folder_id]
    
    media = MediaFileUpload(str(file_path), resumable=True)
    
    file_size = file_path.stat().st_size
    size_mb = file_size / 1024 / 1024
    print(f"📤 Uploading: {file_path.name} ({size_mb:.2f} MB)")
    
    try:
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id, name, webViewLink'
        ).execute()
        
        print(f"✅ Uploaded successfully!")
        print(f"   📄 Name: {file.get('name')}")
        print(f"   🔗 Link: {file.get('webViewLink')}")
        print(f"   🆔 ID: {file.get('id')}")
        
        return file
        
    except HttpError as e:
        print(f"❌ Upload failed: {e}")
        raise


def download_file(service, file_id, output_path=None):
    """
    Download a file from Google Drive.
    
    Args:
        service: Google Drive service instance
        file_id: Google Drive file ID
        output_path: Optional output path (defaults to file name in Drive)
    
    Returns:
        Path: Path to downloaded file
    """
    try:
        # Get file metadata
        file_metadata = service.files().get(fileId=file_id, fields='name, mimeType, size').execute()
        file_name = file_metadata.get('name', 'downloaded_file')
        mime_type = file_metadata.get('mimeType', '')
        file_size = int(file_metadata.get('size', 0)) if file_metadata.get('size') else 0
        
        # Normalize output_path and determine if it's a directory
        if output_path:
            # Check if original path string ends with separator (BEFORE Path normalization)
            # This must be done on the raw string because Path() normalizes separators
            output_path_str = str(output_path)  # Convert to string if it's already a Path
            ends_with_sep = output_path_str.endswith('/') or output_path_str.endswith('\\')
            
            # Now create Path object
            output_path = Path(output_path)
            
            # It's a directory if:
            # 1. It already exists and is a directory, OR
            # 2. It ends with a separator (user explicitly wants a directory)
            is_directory = output_path.is_dir() or ends_with_sep
            
            if is_directory:
                # Create directory if it doesn't exist
                output_path.mkdir(parents=True, exist_ok=True)
                # Save with original filename inside the directory
                output_path = output_path / file_name
            else:
                # It's a file path - create parent directories
                output_path.parent.mkdir(parents=True, exist_ok=True)
                # If user provided just a name without extension, use original extension
                if not output_path.suffix and Path(file_name).suffix:
                    output_path = output_path.with_suffix(Path(file_name).suffix)
        else:
            output_path = Path(file_name)
        
        # Handle Google Workspace files (Docs, Sheets, etc.)
        if mime_type in GOOGLE_WORKSPACE_TYPES:
            export_mime, extension = GOOGLE_WORKSPACE_TYPES[mime_type]
            # Update filename with proper extension
            if not str(output_path).endswith(extension):
                output_path = output_path.with_suffix(extension)
            
            print(f"📥 Exporting: {file_metadata['name']} → {output_path.name}")
            print(f"   💾 Save to: {output_path.absolute()}")
            
            # Check if file already exists
            if output_path.exists():
                response = input(f"⚠️  File '{output_path}' exists. Overwrite? (y/n): ")
                if response.lower() != 'y':
                    print("Download cancelled.")
                    return None
            
            # Export Google Workspace file
            request = service.files().export_media(fileId=file_id, mimeType=export_mime)
            
        else:
            # Regular binary file
            size_str = f"({file_size / 1024 / 1024:.2f} MB)" if file_size > 0 else ""
            print(f"📥 Downloading: {file_name} {size_str}")
            print(f"   💾 Save to: {output_path.absolute()}")
            
            # Check if file already exists
            if output_path.exists():
                response = input(f"⚠️  File '{output_path}' exists. Overwrite? (y/n): ")
                if response.lower() != 'y':
                    print("Download cancelled.")
                    return None
            
            # Download binary file
            request = service.files().get_media(fileId=file_id)
        
        # Execute download
        with open(output_path, 'wb') as f:
            downloader = MediaIoBaseDownload(f, request)
            done = False
            while not done:
                status, done = downloader.next_chunk()
                if status:
                    percent = int(status.progress() * 100)
                    print(f"   ⏳ Progress: {percent}%", end='\r')
        
        print(f"\n✅ Downloaded successfully: {output_path.absolute()}")
        return output_path
        
    except HttpError as e:
        if e.resp.status == 404:
            print(f"❌ File not found on Drive (ID: {file_id})")
        elif e.resp.status == 403:
            error_details = e.error_details[0] if e.error_details else {}
            reason = error_details.get('reason', '')
            if reason == 'fileNotDownloadable':
                print(f"❌ This file type cannot be downloaded directly.")
                print(f"   Try opening it in Google Drive and using File → Download")
            else:
                print(f"❌ Access denied. You may not have permission to download this file.")
        else:
            print(f"❌ Download failed: {e}")
        raise


def search_files(service, query, page_size=10):
    """
    Search for files in Google Drive.
    
    Args:
        service: Google Drive service instance
        query: Search query (e.g., "name contains 'report'")
        page_size: Number of results to return
    
    Returns:
        list: List of file metadata dictionaries
    """
    try:
        results = service.files().list(
            q=query,
            pageSize=page_size,
            fields="nextPageToken, files(id, name, mimeType, modifiedTime, size)"
        ).execute()
        
        items = results.get('files', [])
        
        if not items:
            print("No files found.")
            return []
        
        print(f"\n🔍 Found {len(items)} file(s):")
        print("-" * 80)
        for item in items:
            mod_time = item.get('modifiedTime', 'Unknown')[:10]
            size = item.get('size', 'N/A')
            if size != 'N/A':
                size = f"{int(size) / 1024 / 1024:.2f} MB"
            mime = item['mimeType']
            if mime == 'application/vnd.google-apps.folder':
                file_type = "📁 Folder"
            elif mime in GOOGLE_WORKSPACE_TYPES:
                file_type = "📝 GDoc"
            else:
                file_type = "📄 File"
            print(f"  {file_type} {item['name']:<40} {mod_time} {size:>10}")
            print(f"      ID: {item['id']}")
        print("-" * 80)
        
        return items
        
    except HttpError as e:
        print(f"❌ Search failed: {e}")
        raise


def list_files(service, page_size=10):
    """List recent files in Drive."""
    results = service.files().list(
        pageSize=page_size,
        fields="nextPageToken, files(id, name, modifiedTime, mimeType, size)"
    ).execute()
    
    items = results.get('files', [])
    
    if not items:
        print("No files found.")
    else:
        print(f"\n📂 Recent files:")
        print("-" * 80)
        for item in items:
            mod_time = item.get('modifiedTime', 'Unknown')[:10]
            size = item.get('size', 'N/A')
            if size != 'N/A':
                size = f"{int(size) / 1024 / 1024:.2f} MB"
            else:
                size = '-'
            mime = item['mimeType']
            if mime == 'application/vnd.google-apps.folder':
                file_type = "📁"
            elif mime in GOOGLE_WORKSPACE_TYPES:
                file_type = "📝"
            else:
                file_type = "📄"
            print(f"  {file_type} {item['name']:<40} {mod_time} {size:>10}")
            print(f"      ID: {item['id']}")
        print("-" * 80)


def create_folder(service, folder_name, parent_id=None):
    """Create a folder in Google Drive."""
    metadata = {
        'name': folder_name,
        'mimeType': 'application/vnd.google-apps.folder'
    }
    
    if parent_id:
        metadata['parents'] = [parent_id]
    
    folder = service.files().create(body=metadata, fields='id, name').execute()
    print(f"📁 Created folder: {folder['name']} (ID: {folder['id']})")
    return folder


def main():
    parser = argparse.ArgumentParser(
        description='EH Google Drive Uploader - Upload and download files to/from Google Drive',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Upload:
    eh-gdrive-uploader myfile.zip                 # Upload to root
    eh-gdrive-uploader myfile.zip -f FOLDER_ID    # Upload to specific folder
    eh-gdrive-uploader myfile.zip -n newname.zip  # Rename on upload
  
  Download:
    eh-gdrive-uploader -d FILE_ID                 # Download file
    eh-gdrive-uploader -d FILE_ID -o ./downloads/ # Download to folder
    eh-gdrive-uploader -d FILE_ID -o newname.zip  # Download with new name
  
  Manage:
    eh-gdrive-uploader --list                     # List recent files
    eh-gdrive-uploader --search "report"          # Search files by name
    eh-gdrive-uploader --setup                    # Show setup instructions
        """
    )
    
    # Upload arguments
    parser.add_argument('file', nargs='?', help='File to upload')
    parser.add_argument('-f', '--folder', help='Destination folder ID for upload')
    parser.add_argument('-n', '--name', help='Rename file on Drive (upload only)')
    
    # Download arguments
    parser.add_argument('-d', '--download', metavar='FILE_ID', help='Download file by ID')
    parser.add_argument('-o', '--output', help='Output path for download (file or directory)')
    
    # Management arguments
    parser.add_argument('-l', '--list', action='store_true', help='List recent files')
    parser.add_argument('-s', '--search', metavar='QUERY', help='Search files by name')
    parser.add_argument('--setup', action='store_true', help='Show setup help')
    parser.add_argument('-v', '--version', action='version', version=f'%(prog)s {VERSION}')
    
    args = parser.parse_args()
    
    if args.setup:
        print(f"""
EH Google Drive Uploader v{VERSION} Setup

1. Go to https://console.cloud.google.com/
2. Create a new project (top-left dropdown)
3. Enable the Google Drive API:
   - Navigation menu → APIs & Services → Library
   - Search "Google Drive API" → Click Enable
4. Create credentials:
   - APIs & Services → Credentials
   - Create Credentials → OAuth client ID
   - Application type: Desktop application
   - Name: EH Drive Uploader
   - Download JSON
5. Create directory: {CONFIG_DIR}
6. Move downloaded file to: {CREDENTIALS_FILE}
7. Run: eh-gdrive-uploader --help

First run opens browser for authorization.
Token saved automatically for subsequent runs.

Note: Google Docs/Sheets/Slides will be exported to Office format (.docx, .xlsx, .pptx)
        """)
        return
    
    ensure_config_dir()
    service = get_drive_service()
    
    # Handle download
    if args.download:
        try:
            download_file(service, args.download, args.output)
        except Exception as e:
            print(f"\n❌ Error: {e}")
            sys.exit(1)
        return
    
    # Handle search
    if args.search:
        try:
            search_files(service, f"name contains '{args.search}'")
        except Exception as e:
            print(f"\n❌ Error: {e}")
            sys.exit(1)
        return
    
    # Handle list
    if args.list:
        list_files(service)
        return
    
    # Handle upload (default)
    if args.file:
        try:
            upload_file(service, args.file, args.folder, args.name)
        except KeyboardInterrupt:
            print("\n\n⚠️ Upload cancelled by user")
            sys.exit(0)
        except Exception as e:
            print(f"\n❌ Error: {e}")
            sys.exit(1)
        return
    
    # No arguments provided
    parser.print_help()
    sys.exit(1)


if __name__ == '__main__':
    main()
