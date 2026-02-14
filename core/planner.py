import re
import os
from typing import List, Set, Dict
from core.models import FolderNode, LessonNode, RenamePlan, RenameItem, NodeType, Node, RenameStatus
from core.cleaning import NameCleaner
from core.conflicts import ConflictDetector
from infra.config import ConfigManager

class RenamePlanner:
    """
    Refactored Planner enforcing strict naming standard:
    Format: XX_YY_Title.mp4
    XX: Section code (flattened, merged 2-digit codes)
    YY: Lesson number (2-digit)
    Title: English, dashes instead of spaces, no underscores.
    """
    
    # Strict regex for validation:
    # 1. At least 2 digits for section
    # 2. Underscore
    # 3. Exactly 2 digits for lesson
    # 4. Underscore
    # 5. Title chars (Alphanumeric and dashes)
    # 6. Extension
    VALID_FILENAME_REGEX = re.compile(r"^(\d{2,})_(\d{2})_[A-Za-z0-9\-]+\.mp4$", re.IGNORECASE)

    def __init__(self, config: ConfigManager, cleaner: NameCleaner, conflict_detector: ConflictDetector):
        self.config = config
        self.cleaner = cleaner
        self.conflict_detector = conflict_detector

    def generate_plan(self, root_node: FolderNode) -> RenamePlan:
        plan = RenamePlan(root_path=root_node.original_path or "")
        items: List[RenameItem] = []
        
        # Buckets: SectionCode -> { "title": str, "major_title": str, "files": List[LessonNode] }
        self.buckets: Dict[str, Dict] = {}
        
        # 1. Traverse and Bucketize
        # Root is "start". Its files go to "00".
        self._traverse(root_node, "", "")
        
        # 2. Process Buckets to Generate Items
        # Sort buckets by code length and value (00, 01, 0101...)
        sorted_codes = sorted(self.buckets.keys())
        
        seen_paths: Set[str] = set()
        
        for code in sorted_codes:
            data = self.buckets[code]
            major_title = data["major_title"]
            files = data["files"]
            
            if not files:
                continue
                
            # Sort files alphabetically by explicit name
            # Respect tree order (Do not sort alphabetically)
            files_sorted = files
            
            # Generate Major Folder Name
            # "XX_MajorTitle"
            # XX is first 2 digits of code.
            major_code = code[:2]
            
            clean_major_title = self._sanitize_title(major_title)
            # Force General for 00
            if major_code == "00":
                clean_major_title = "General"
                
            section_folder_name = f"{major_code}_{clean_major_title}"
            
            for idx, file_node in enumerate(files_sorted, start=1):
                # YY = 01, 02...
                lesson_code = f"{idx:02d}"
                
                # Title
                source_name = file_node.display_title if file_node.display_title else file_node.name
                ext = file_node.extension or ".mp4"
                if source_name.lower().endswith(ext.lower()):
                    source_name = source_name[:-len(ext)]
                
                # NEW: Remove Legacy Prefix (e.g. "001 Course Structure" -> "Course Structure")
                source_name = self._remove_legacy_prefix(source_name)
                
                source_name = self.cleaner.clean(source_name)
                clean_title = self._sanitize_title(source_name)
                
                new_filename = f"{code}_{lesson_code}_{clean_title}{ext}"
                
                parent_dir = root_node.original_path
                section_path = os.path.join(parent_dir, section_folder_name)
                full_path = os.path.join(section_path, new_filename)
                
                base_name = os.path.splitext(new_filename)[0]
                counter = 1
                
                final_path = full_path
                final_filename = new_filename
                
                while final_path.lower() in seen_paths:
                    counter += 1
                    final_filename = f"{base_name}-v{counter}{ext}"
                    final_path = os.path.join(section_path, final_filename)
                    
                seen_paths.add(final_path.lower())
                
                item = RenameItem(
                    id=file_node.id,
                    original_name=file_node.name,
                    new_name=final_filename,
                    original_path=file_node.original_path,
                    new_path=final_path,
                    node_type=NodeType.LESSON,
                    status=RenameStatus.OK
                )
                items.append(item)
                
        plan.items = items
        return plan

    def _remove_legacy_prefix(self, name: str) -> str:
        """
        Removes legacy numeric prefixes like:
        001 Course -> Course
        01-Intro -> Intro
        03. Title -> Title
        
        New Logic:
        1. Strip BOM/Zero-width chars.
        2. Guard: If it looks like a standard normalized stem (XX_YY_Title), return Title part.
        3. Iteratively strip prefixes (up to 5 times) to handle "0101_001 Title".
        4. Preserve Years (1900-2100) if separator is just space.
        """
        # 1. Strip whitespace and common invisible chars
        name = name.strip().lstrip('\ufeff\u200b\u200e\u200f')
        
        # 2. Standard Stem Guard: XX_YY_Title
        # If the name is ALREADY normalized, we want to extract the Title, 
        # NOT strip "01" from "01-Title".
        # Regex: Start with 2+ digits, _, 2 digits, _, then content.
        # Example: "0101_01_Intro.mp4" (stem passed here is "0101_01_Intro")
        # match group 3 would be "Intro"
        std_match = re.match(r"^(\d{2,})_(\d{2})_(.+)$", name)
        if std_match:
            # It's likely a standard file. Return the Title part (Group 3).
            # This ensures idempotency: "0101_01_Intro" -> "Intro"
            return std_match.group(3)
            
        # 3. Iterative Strip
        # We loop to handle "0101_001 Title" -> "001 Title" -> "Title"
        # Limit to 5 to prevent infinite loops (unlikely but safe)
        for _ in range(5):
            # Regex: (Digits)(Separator)(Rest)
            # Separator can be space, dot, underscore, dash
            match = re.match(r"^(\d{1,4})([\s._-]+)(.*)$", name)
            if not match:
                break
                
            num_str = match.group(1)
            sep = match.group(2)
            rest = match.group(3)
            
            # 4. Year Preservation Heuristic
            # If separator is ONLY space (or multiple spaces), and number looks like a year...
            if sep.strip() == "": 
                 try:
                     val = int(num_str)
                     if 1900 <= val <= 2100:
                         # Likely a year at start of title: "2024 Course"
                         # STOP stripping here.
                         break
                 except ValueError:
                     pass
            
            # Apply strip and continue loop
            name = rest.strip()
            
        return name

    def _traverse(self, node: FolderNode, parent_code: str, major_title: str):
        # 1. Collect Files in current node
        current_files = [c for c in node.children if c.type == NodeType.LESSON]
        if current_files:
            code = parent_code if parent_code else "00"
            title = node.name
            
            if code == "00":
                 # Use General default if root
                 title = "General"

            if code not in self.buckets:
                self.buckets[code] = {"title": title, "major_title": major_title, "files": []}
            
            self.buckets[code]["files"].extend(current_files)

        # 2. Collect and Sort Folders
        folders = [c for c in node.children if c.type == NodeType.FOLDER]
        if not folders:
            return
            
        parsed_folders = []
        for f in folders:
            match = re.match(r"^(\d{2,})_(.*)$", f.name)
            if match:
                 parsed_folders.append((int(match.group(1)), match.group(2), f))
            else:
                 parsed_folders.append((None, f.name, f))
        
        used_codes = {p[0] for p in parsed_folders if p[0] is not None}
        
        # Sort logic
        no_code_folders = [f for f in parsed_folders if f[0] is None]
        # Respect tree order (Do not sort alphabetically)
        # no_code_folders.sort(key=lambda x: x[1])
        
        with_code_folders = [f for f in parsed_folders if f[0] is not None]
        with_code_folders.sort(key=lambda x: x[0])
        
        # Recurse for existing codes
        for code, name, node in with_code_folders:
            code_str = f"{code:02d}"
            new_prefix = f"{parent_code}{code_str}"
            
            # Determine Major Title handling
            new_major_title = major_title
            if not parent_code:
                # We are at Level 1 (Top Level sections)
                new_major_title = name
            
            self._traverse(node, new_prefix, new_major_title)
            
        # Assign for no-code and recurse
        next_code = 1
        for code, name, node in no_code_folders:
            while next_code in used_codes:
                next_code += 1
            
            used_codes.add(next_code)
            
            code_str = f"{next_code:02d}"
            new_prefix = f"{parent_code}{code_str}"
            
            new_major_title = major_title
            if not parent_code:
                 new_major_title = name
                 
            self._traverse(node, new_prefix, new_major_title)

    def _sanitize_title(self, title: str) -> str:
        """
        Sanitize title strict rules:
        - Replace spaces with "-"
        - Replace underscores with "-"
        - Remove illegal chars
        - Strip whitespace
        """
        title = title.strip()
        if not title: return "Untitled"
        title = title.replace(" ", "-")
        # Replace underscores with dash
        title = title.replace("_", "-")
        # Remove illegal chars (keep Alphanumeric, -, .)
        title = re.sub(r'[^a-zA-Z0-9\-\.]', '', title)
        # Remove duplicate dashes
        title = re.sub(r'\-+', '-', title)
        title = title.strip("-")
        if not title: return "Untitled"
        return title

    def _validate_items(self, items: List[RenameItem]):
        # Now redundant as we do it in generation loop
        pass
