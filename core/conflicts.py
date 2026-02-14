import os
import re
from typing import List, Tuple, Set, Dict
from core.models import RenameItem, RenameStatus

class ConflictDetector:
    def __init__(self):
        self.illegal_chars = r'[<>:"/\\|?*]'
        self.max_path_length = 260 # Classic Windows limit

    def validate_plan(self, items: List[RenameItem]) -> List[RenameItem]:
        destination_paths: Dict[str, List[RenameItem]] = {}
        
        # Reset status first
        for item in items:
            if item.status == RenameStatus.skip:
                continue
            item.status = RenameStatus.OK
            item.error_message = None

            # 1. Check illegal characters
            if re.search(self.illegal_chars, os.path.basename(item.new_name)):
                item.status = RenameStatus.INVALID
                item.error_message = f"Contains illegal characters: {self.illegal_chars}"
                continue

            # 2. Check path length
            if len(item.new_path) >= self.max_path_length:
                item.status = RenameStatus.INVALID
                item.error_message = f"Path too long ({len(item.new_path)} > {self.max_path_length})"
                continue

            # Group by destination for duplicate check
            norm_path = os.path.normpath(item.new_path).lower()
            if norm_path not in destination_paths:
                destination_paths[norm_path] = []
            destination_paths[norm_path].append(item)

        # 3. Check duplicates
        for path, duplicates in destination_paths.items():
            if len(duplicates) > 1:
                for item in duplicates:
                    item.status = RenameStatus.CONFLICT
                    item.error_message = "Duplicate destination path"

        return items

    def resolve_conflicts(self, items: List[RenameItem]) -> List[RenameItem]:
        # Simple auto-resolution: append _1, _2
        # This is destructive to the plan names, so uses should apply manually or accept auto-fix
        # For now, just a helper method, not auto-applied constantly
        
        destination_counts: Dict[str, int] = {}
        
        for item in items:
             if item.status == RenameStatus.CONFLICT:
                 base, ext = os.path.splitext(item.new_name)
                 parent = os.path.dirname(item.new_path)
                 
                 count = destination_counts.get(item.new_path, 0) + 1
                 destination_counts[item.new_path] = count
                 
                 if count > 1:
                     new_filename = f"{base}_{count}{ext}"
                     item.new_name = new_filename
                     item.new_path = os.path.join(parent, new_filename)
                     item.status = RenameStatus.OK
                     item.error_message = None
        
        # Re-validate to ensure no new conflicts were created
        return self.validate_plan(items)
