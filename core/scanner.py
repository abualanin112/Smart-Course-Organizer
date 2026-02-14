import os
from natsort import natsorted
from typing import List, Union, Optional
from core.models import FolderNode, LessonNode, NodeType
from infra.fs import FileSystemAdapter

class CourseScanner:
    def __init__(self, fs: FileSystemAdapter):
        self.fs = fs

    def scan(self, root_path: str) -> FolderNode:
        root_node = FolderNode(
            name=os.path.basename(root_path),
            original_path=root_path,
            has_children_loaded=True,
            display_title=os.path.basename(root_path)
        )
        self._scan_recursive(root_node)
        return root_node

    def _scan_recursive(self, parent_node: FolderNode):
        if not parent_node.original_path:
            return

        try:
            with self.fs.scandir(parent_node.original_path) as it:
                entries = list(it)
        except OSError:
            # Permission denied or path not found
            return

        # Sort naturally
        entries_sorted = natsorted(entries, key=lambda e: e.name)

        for entry in entries_sorted:
            if entry.is_dir():
                folder_node = FolderNode(
                    name=entry.name,
                    parent_id=parent_node.id,
                    original_path=entry.path,
                    has_children_loaded=False, # For lazy loading optimization in UI
                    display_title=entry.name
                )
                # In MVP recursion is fine, for huge trees we might want to defer this
                # But Requirement says "Lazy Loading Tree Model", so maybe we should stop here
                # and let the UI trigger further scans?
                # However, for the "Rename Plan" to work, we need the full tree structure.
                # So we should probably scan everything heavily in background, or lazy load in UI
                # but have scanner support both modes.
                # For now, let's do full recursive scan for simplicity of planner, 
                # but UI can request a fresh scan of a subtree.
                
                # RECURSIVE SCAN NOW:
                self._scan_recursive(folder_node)
                
                folder_node.has_children_loaded = True
                parent_node.children.append(folder_node)
                
            elif entry.is_file():
                lesson_node = LessonNode(
                    name=entry.name,
                    parent_id=parent_node.id,
                    original_path=entry.path,
                    extension=os.path.splitext(entry.name)[1].lower(),
                    display_title=entry.name
                )
                parent_node.children.append(lesson_node)
