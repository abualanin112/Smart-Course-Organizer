import os
from infra.fs import FileSystemAdapter

class CleanupManager:
    """
    Handles safe cleanup of empty directories after migration.
    Rules:
    - Never delete root.
    - Only delete empty directories.
    - Perform deletion bottom-up.
    - Skip system files like .DS_Store (treat as empty if only these exist).
    """
    def __init__(self, fs: FileSystemAdapter):
        self.fs = fs

    def cleanup(self, root_path: str):
        """
        Recursively delete empty folders bottom-up.
        """
        # We need to walk bottom-up. os.walk with topdown=False does this.
        # But we use fs adapter. Adapter might not support walk?
        # Standard fs adapter usually wraps os.
        # Let's assume standard os.walk for now or implement recursive.
        
        # Security check: exist
        if not self.fs.exists(root_path):
            return

        for dirpath, dirnames, filenames in os.walk(root_path, topdown=False):
            if dirpath == root_path:
                continue
                
            # Check if empty (ignoring system files)
            if self._is_effectively_empty(filenames, dirpath):
                try:
                    # Double check no subdirs? 
                    # topdown=False means we visited subdirs first. 
                    # If we deleted them, good. If not, rmdir will fail safely.
                    # We should try to remove.
                    
                    # If there are system files, we must remove them first
                    self._remove_system_files(dirpath, filenames)
                    
                    os.rmdir(dirpath)
                    print(f"Cleaned up empty dir: {dirpath}")
                except OSError:
                    # Directory not empty (maybe subdirs remained)
                    pass

    def _is_effectively_empty(self, filenames, dirpath):
        ignored = {'.ds_store', 'thumbs.db', 'desktop.ini'}
        for f in filenames:
            if f.lower() not in ignored:
                return False
        return True

    def _remove_system_files(self, dirpath, filenames):
        ignored = {'.ds_store', 'thumbs.db', 'desktop.ini'}
        for f in filenames:
            if f.lower() in ignored:
                try:
                    os.remove(os.path.join(dirpath, f))
                except OSError:
                    pass
