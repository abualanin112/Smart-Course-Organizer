import os
import uuid
from typing import List, Tuple, Callable
from core.models import RenamePlan, RenameItem, RenameStatus
from infra.fs import FileSystemAdapter
from infra.storage import StorageAdapter
from core.events import AppEvent, ProgressEvent
from core.cleanup import CleanupManager

class RenameExecutor:
    def __init__(self, fs: FileSystemAdapter, storage: StorageAdapter, cleanup_manager: CleanupManager):
        self.fs = fs
        self.storage = storage
        self.cleanup_manager = cleanup_manager

    def execute_plan(self, plan: RenamePlan, progress_callback: Callable[[ProgressEvent], None] = None) -> bool:
        items = [i for i in plan.items if i.status == RenameStatus.OK]
        if not items:
            return True

        tx_id = str(uuid.uuid4())
        self.storage.create_transaction(tx_id, "Batch Rename")
        
        root_path = plan.root_path
        staging_dir = os.path.join(root_path, ".smart_staging")
        if not self.fs.exists(staging_dir):
            self.fs.mkdir(staging_dir)

        # Phase 1: Staging (Deepest First)
        # Move children out before parents to avoid "file not found"
        # Sort by length of original path descending
        items_staging_order = sorted(items, key=lambda i: len(i.original_path), reverse=True)
        
        staged_items: List[Tuple[RenameItem, str]] = [] # item, temp_path
        total_steps = len(items) * 2
        current_step = 0

        try:
            for item in items_staging_order:
                current_step += 1
                if progress_callback:
                    progress_callback(ProgressEvent("Staging", current_step, total_steps, f"Staging {item.original_name}"))

                if not item.original_path or not self.fs.exists(item.original_path):
                    continue

                # Use unique ID for temp name in staging dir
                temp_name = str(uuid.uuid4())
                temp_path = os.path.join(staging_dir, temp_name)
                
                self.fs.rename(item.original_path, temp_path)
                staged_items.append((item, temp_path))

            # Phase 2: Final Rename (Shallowest First)
            # Create parents before moving children in
            # Sort by length of new path ascending
            # But we need to use the `staged_items` list which maps item -> temp_path
            # Let's map temp paths back to items for sorting
            
            # Actually, `staged_items` contains the item object.
            # So valid staged items are those in `staged_items`.
            
            # Sort valid staged items
            items_apply_order = sorted(staged_items, key=lambda x: len(x[0].new_path), reverse=False)

            for item, temp_path in items_apply_order:
                current_step += 1
                if progress_callback:
                    progress_callback(ProgressEvent("Applying", current_step, total_steps, f"Renaming to {item.new_name}"))

                # Ensure subdir exists
                valid_dir = os.path.dirname(item.new_path)
                if not self.fs.exists(valid_dir):
                    self.fs.mkdir(valid_dir)
                
                # Check if target exists (should be clear if planner was right, but strictly speaking conflict check handles this)
                # But if we rename A -> B, and B existed? Conflict check handles.
                
                self.fs.rename(temp_path, item.new_path)
                
                self.storage.add_operation(tx_id, item.original_path, item.new_path)

            self.storage.complete_transaction(tx_id)
            
            # Cleanup staging dir
            try:
                os.rmdir(staging_dir)
            except OSError:
                pass # Not empty? Should be empty if all succeeded.
                
            # Perform Post-Migration Cleanup
            if self.cleanup_manager:
                self.cleanup_manager.cleanup(root_path)
                
            return True

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"Execution failed: {e}. Rolling back...")
            # Rollback: Move safely back from temp to original
            # Reverse of Staging is Shallowest First? 
            # Original paths: parents must exist before children.
            # So sort by length of original_path ASC.
            
            rollback_order = sorted(staged_items, key=lambda x: len(x[0].original_path), reverse=False)
            
            for item, temp_path in rollback_order:
                try:
                    if self.fs.exists(temp_path):
                        parent = os.path.dirname(item.original_path)
                        if not self.fs.exists(parent):
                            self.fs.mkdir(parent)
                        self.fs.rename(temp_path, item.original_path)
                except Exception as rb_e:
                     print(f"Rollback failed for {item.original_name}: {rb_e}")
            
            try:
                os.rmdir(staging_dir)
            except OSError:
                pass
            
            return False
