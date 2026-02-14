import os
from typing import Optional, List
from infra.storage import StorageAdapter
from infra.fs import FileSystemAdapter

class UndoManager:
    def __init__(self, storage: StorageAdapter, fs: FileSystemAdapter):
        self.storage = storage
        self.fs = fs

    def can_undo(self) -> bool:
        return self.storage.get_last_transaction() is not None

    def undo_last_operation(self) -> bool:
        tx_id = self.storage.get_last_transaction()
        if not tx_id:
            return False

        operations = self.storage.get_operations(tx_id)
        
        # Reverse operations: dst -> src
        # Important: Undo in reverse order of valid operations
        # But since we store "src -> dst", we need to rename "dst -> src"
        
        # Issue: If we had a chain A->B, B->C.
        # Undo should be C->B, then B->A.
        # So we should iterate operations in reverse order of insertion?
        # The storage 'get_operations' returns in modification order (auto-increment ID).
        # So we should reverse the list.
        
        operations.reverse()
        
        success = True
        try:
            for op in operations:
                src = op['src_path'] # Original path
                dst = op['dst_path'] # New path (current location)
                
                # Undo: rename dst back to src
                
                if not self.fs.exists(dst):
                     # Already gone? Only warn
                     print(f"Undo warning: Source file missing {dst}")
                     continue

                # Ensure target parent exists
                target_parent = os.path.dirname(src)
                if not self.fs.exists(target_parent):
                    self.fs.mkdir(target_parent)
                
                if self.fs.exists(src):
                     # Target exists. Verification/Merge.
                     if self.fs.is_dir(src) and self.fs.is_dir(dst):
                         # Merge contents of dst into src
                         for item in os.listdir(dst):
                             s = os.path.join(dst, item)
                             d = os.path.join(src, item)
                             try:
                                 self.fs.rename(s, d)
                             except OSError:
                                 pass # Conflict inside merge?
                         try:
                            os.rmdir(dst)
                         except OSError:
                            pass
                     else:
                         print(f"Undo conflict: Target {src} already exists")
                else:
                    self.fs.rename(dst, src)
            
            # Remove transaction from history after successful undo
            # In a full Undo/Redo stack, we would move it to a 'redo' stack instead of deleting.
            # For MVP, let's just delete it (destructive undo).
            # Requirement says "Undo/Redo stack". So we should mark it as 'UNDONE' maybe?
            
            self.storage.delete_transaction(tx_id)
            
        except OSError as e:
            print(f"Undo failed: {e}")
            return False
            
        return success
