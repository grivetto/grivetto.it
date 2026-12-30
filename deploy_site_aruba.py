import ftplib
import os
import sys

# Configuration (read from environment / GitHub Actions Secrets)
FTP_HOST = os.environ.get("FTP_HOST") or "ftp.grivetto.it"
FTP_USER = os.environ.get("FTP_USER") or "6539170@aruba.it"
FTP_PASS = os.environ.get("FTP_PASS") or ""
LOCAL_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agenzia-immobiliare", "dist")
REMOTE_TARGET_DIR = "www.grivetto.it"

def clean_remote_dir(ftp, dir_path="."):
    """
    Recursively deletes all files and directories in the given remote directory,
    skipping special directories like cgi-bin.
    """
    print(f"Cleaning remote directory: {dir_path}")
    
    try:
        items = []
        ftp.retrlines(f'MLSD {dir_path}', items.append)
        
        for item in items:
            parts = item.split(";")
            name = parts[-1].strip()
            type_fact = [p for p in parts if p.startswith("type=")][0]
            
            if name in ('.', '..', 'cgi-bin'):
                continue
                
            full_path = f"{dir_path}/{name}" if dir_path != "." else name

            if "type=dir" in type_fact:
                clean_remote_dir(ftp, full_path)
                print(f"Removing remote directory: {full_path}")
                try:
                    ftp.rmd(full_path)
                except Exception as e:
                    print(f"Failed to remove directory {full_path}: {e}")
            else:
                print(f"Removing remote file: {full_path}")
                try:
                    ftp.delete(full_path)
                except Exception as e:
                    print(f"Failed to delete file {full_path}: {e}")
                    
    except ftplib.error_perm as e:
        print(f"MLSD failed or not supported in {dir_path}: {e}. Trying fallback.")
        fallback_clean(ftp, dir_path)

def fallback_clean(ftp, dir_path="."):
    print(f"Using fallback clean for: {dir_path}")
    files = []
    try:
        ftp.retrlines(f'LIST {dir_path}', files.append)
    except Exception as e:
        print(f"Error listing {dir_path}: {e}")
        return

    for line in files:
        parts = line.split(maxsplit=8)
        if len(parts) < 9: 
            continue
        name = parts[8]
        if name in ('.', '..', 'cgi-bin'): 
            continue
        
        full_path = f"{dir_path}/{name}" if dir_path != "." else name
        
        if line.startswith('d'):
            fallback_clean(ftp, full_path)
            try:
                ftp.rmd(full_path)
                print(f"Removed directory: {full_path}")
            except Exception as e:
                print(f"Failed to remove directory {full_path}: {e}")
        else:
            try:
                ftp.delete(full_path)
                print(f"Removed file: {full_path}")
            except Exception as e:
                print(f"Failed to delete file {full_path}: {e}")

def upload_dir(ftp, local_dir, remote_dir):
    """
    Recursively uploads local directory to remote server.
    """
    if not os.path.exists(local_dir):
        print(f"Local directory not found: {local_dir}")
        return

    # Ensure remote dir exists
    try:
        ftp.mkd(remote_dir)
        print(f"Created remote directory: {remote_dir}")
    except ftplib.error_perm:
        pass

    for item in os.listdir(local_dir):
        local_path = os.path.join(local_dir, item)
        remote_path = f"{remote_dir}/{item}"

        if os.path.isdir(local_path):
            upload_dir(ftp, local_path, remote_path)
        else:
            print(f"Uploading file: {remote_path}")
            try:
                with open(local_path, 'rb') as f:
                    ftp.storbinary(f"STOR {remote_path}", f)
            except Exception as e:
                print(f"Error uploading {item}: {e}")

def main():
    if not FTP_PASS:
        print("Deployment failed: missing FTP_PASS environment variable (set FTP_PASS in GitHub Secrets).", file=sys.stderr)
        sys.exit(1)
    try:
        print(f"Connecting to {FTP_HOST}...")
        ftp = ftplib.FTP(FTP_HOST, timeout=30)
        ftp.login(FTP_USER, FTP_PASS)
        print("Logged in.")

        # Clean remote target dir
        print(f"Cleaning remote target directory '{REMOTE_TARGET_DIR}'...")
        clean_remote_dir(ftp, REMOTE_TARGET_DIR)

        # Upload site to target dir
        print(f"Starting upload to {REMOTE_TARGET_DIR}...")
        upload_dir(ftp, LOCAL_ROOT, REMOTE_TARGET_DIR)

        ftp.quit()
        print("Deployment to Aruba completed successfully!")
    except Exception as e:
        print(f"Deployment failed: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
