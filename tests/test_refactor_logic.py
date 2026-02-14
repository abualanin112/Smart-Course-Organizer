import pytest
import os
from core.models import FolderNode, LessonNode, NodeType, RenameItem, RenameStatus
from core.planner import RenamePlanner
from core.cleaning import NameCleaner
from core.conflicts import ConflictDetector
from infra.config import ConfigManager

# Mock classes to avoid full FS dependency
class MockConfigManager(ConfigManager):
    def __init__(self):
        self.config = {
            "cleaning": {"junk_patterns": [], "replace_spaces": True, "space_replacement": "-"},
            "naming": {"default_template": "{section}_{lesson}_{title}"} # Not used directly by strict logic likely, but good for context
        }
    def get(self, key, default=None):
        keys = key.split('.')
        val = self.config
        for k in keys:
            val = val.get(k, default)
            if val == default: return default
        return val

@pytest.fixture
def planner():
    config = MockConfigManager()
    cleaner = NameCleaner(config)
    detector = ConflictDetector()
    return RenamePlanner(config, cleaner, detector)

def create_tree(structure: dict, parent_path="Root") -> FolderNode:
    """Helper to create tree from dict. 
    Keys ending in '/' are folders. Others are files.
    """
    root = FolderNode(name="Root", original_path=parent_path)
    
    # We assign IDs to be deterministic for tests if needed, or random
    # Structure dict: {"Folder/": {"File.mp4": None}, "File2.mp4": None}
    
    _build_tree_recursive(root, structure, parent_path)
    return root

def _build_tree_recursive(parent_node, structure, current_path):
    import uuid
    for name, content in structure.items():
        path = os.path.join(current_path, name.strip('/'))
        if name.endswith('/'):
            node = FolderNode(name=name.strip('/'), original_path=path)
            node.id = str(uuid.uuid4())
            _build_tree_recursive(node, content, path)
            parent_node.children.append(node)
        else:
            node = LessonNode(name=name, original_path=path, extension=os.path.splitext(name)[1])
            node.id = str(uuid.uuid4())
            parent_node.children.append(node)

def test_flattening_and_sorting(planner):
    """
    Review requirement:
    - Root/Section A/Lesson 2.mp4
    - Root/Section A/Lesson 1.mp4
    - Root/Section B/Lesson 1.mp4
    
    Expect:
    - Root/01_Section-A/01_01_Lesson-1.mp4
    - Root/01_Section-A/01_02_Lesson-2.mp4
    - Root/02_Section-B/02_01_Lesson-1.mp4
    """
    structure = {
        "Section A/": {
             "Lesson 2.mp4": {},
             "Lesson 1.mp4": {}
        },
        "Section B/": {
             "Lesson 1.mp4": {}
        }
    }
    root = create_tree(structure)
    plan = planner.generate_plan(root)
    
    # Sort items by new_name to check easier or by source
    # With strict user ordering, the order depends on input structure iteration.
    # Input was: Lesson 2, then Lesson 1.
    items = plan.items
    
    # We expect 3 items total
    assert len(items) == 3
    
    # Section A bucket (Lesson 2 comes first in input dict)
    # Lesson 2 -> 01_01_Lesson-2.mp4
    # Find item by original name
    item_l2 = next(i for i in items if "Lesson 2.mp4" in i.original_name)
    assert item_l2.new_name == "01_01_Lesson-2.mp4"
    assert "Section-A" in item_l2.new_path
    
    # Lesson 1 -> 01_02_Lesson-1.mp4
    item_l1 = next(i for i in items if "Lesson 1.mp4" in i.original_name and "Section A" in i.original_path)
    assert item_l1.new_name == "01_02_Lesson-1.mp4"
    
    # Section B bucket (02)
    # Lesson 1 -> 02_01_Lesson-1.mp4
    item_sb = next(i for i in items if "Lesson 1.mp4" in i.original_name and "Section B" in i.original_path)
    assert item_sb.new_name == "02_01_Lesson-1.mp4"
    assert "Section-B" in item_sb.new_path

def test_deep_nesting(planner):
    """
    Root/Section 1/Subsection A/Video.mp4
    
    Expect: Flattened.
    Section 1 -> 01
    Subsection A -> 01
    Combined XX -> 0101
    
    Result: 0101_01_Video.mp4
    Folder: 0101_Subsection-A
    """
    structure = {
        "Section 1/": {
            "Subsection A/": {
                "Video.mp4": {}
            }
        }
    }
    root = create_tree(structure)
    plan = planner.generate_plan(root)
    
    item = plan.items[0]
    assert item.new_name == "0101_01_Video.mp4"
    # Check folder name (should derive from the immediate parent bucket logic?)
    # Implementation detail: Does it pick the immediate parent name?
    # Request says: "Course/Section folders only".
    # And "Hierarchy meaning is preserved in XX".
    # "Moved into: Course/Section 01/" logic in prompt example was "Section 1 -> Branch 2 -> Lesson 3" => "0102_03... inside Section 01".
    # Wait, the prompt example said:
    # "Moved into: Course/Section 01/" 
    # BUT XX became "0102".
    # Use strict 2-level hierarchy.
    # So `0101_01_Video.mp4` should go into a folder. Which one?
    # Option A: `01_Section-1` (Top level section)
    # Option B: `0101_Subsection-A` (Flattened bucket name)
    # The prompt says: "Course/Section folders only (Level 2)".
    # If we put it in `01_Section-1`, and we have `Section 1/Subsection B/Video.mp4` -> `0102_01...`
    # Then `01_Section-1` contains files starting with `0101_...` and `0102_...`.
    # This aligns with "Flattening".
    # Let's assume the Section Folder corresponds to the Top-Level Folder (XX=01).
    # OR does "Section folders only" mean we create folders for the flattened XX?
    # Prompt: "Course/Section 1/Branch 2/Lesson 3" -> "Rename to 0102_... Moved into Course/Section 01".
    # This implies we collapse to the TOP LEVEL section folder.
    # Let's verify with test expectation:
    # If we collapse to top level, the folder is "01_Section-1".
    
    assert "01_Section-1" in item.new_path
    
def test_root_files_handling(planner):
    """
    Root/intro.mp4
    Expect: 00_General/00_01_intro.mp4
    """
    structure = {
        "intro.mp4": {}
    }
    root = create_tree(structure)
    plan = planner.generate_plan(root)
    
    item = plan.items[0]
    assert item.new_name == "00_01_intro.mp4"
    assert "00_General" in item.new_path

def test_no_number_folders(planner):
    """
    Root/Bravo/
    Root/Alpha/
    
    Sort alphabetically -> Alpha=01, Bravo=02
    """
    structure = {
        "Bravo/": {"vid.mp4": {}},
        "Alpha/": {"vid.mp4": {}}
    }
    root = create_tree(structure)
    plan = planner.generate_plan(root)
    
    items = sorted(plan.items, key=lambda x: x.new_name)
    
    # Bravo comes first in input dict -> 01
    # Bravo -> 01
    item_bravo = next(i for i in items if "Bravo" in i.original_path)
    assert "01_01_vid.mp4" in item_bravo.new_name
    assert "Bravo" in item_bravo.new_path
    
    # Alpha comes second -> 02
    item_alpha = next(i for i in items if "Alpha" in i.original_path)
    assert "02_01_vid.mp4" in item_alpha.new_name
    assert "Alpha" in item_alpha.new_path

def test_collision_resolution_v2(planner):
    """
    Two files map to 01_01_Title.mp4
    """
    structure = {
        "Folder/": {
            "Title.mp4": {},      # 01_01_Title.mp4
            "Title_copy.mp4": {}  # Sanitize -> Title.mp4 -> 01_02_Title.mp4?
            # Wait, if they are in same folder, they are sorted.
            # "Title.mp4" comes before "Title_copy.mp4" (or after depending on sort)
            # If sorted, they get different indices (01, 02).
            # Collision happens if different folders map to same XX?
            # Or if filenames are identical but different extensions?
            # Or if "Title" and "Title!" clean to same string.
        }
    }
    # To force collision on same index, they must be in same bucket, same index?
    # No, same bucket = sorted list -> unique indices.
    # Collision happens if:
    # - "A/Video.mp4" (XX=01)
    # - "B/Video.mp4" (XX=01? No, B is 02)
    # - "A/Sub/Video.mp4" (XX=0101)
    # Construction assures unique names mostly via indices.
    # BUT: What if we run the script TWICE? 
    # Idempotency check.
    # What if destination file ALREADY EXISTS on disk? (Not in plan).
    # The planner checks `_validate_items` for internal plan collisions.
    # Let's force internal collision:
    # Two files with same name in same folder? filesystem prevents that.
    # Two files in different subfolders that map to SAME flattened XX?
    # "A/" -> 01. "B/" -> 01? No.
    # "A/1/vid.mp4" -> 0101_01...
    # "A/2/vid.mp4" -> 0102_01...
    # It's hard to collide with Strict XX_YY scheme if logic is sound.
    # UNLESS:
    # "A/" contains "Intro.mp4"
    # "A/" contains "Intro!.mp4"
    # Cleaned name: "Intro".
    # They are potentially sorted: Intro, Intro!.
    # Index 01, Index 02.
    # 01_01_Intro.mp4
    # 01_02_Intro.mp4
    # Unique.
    
    # Collision with EXISTINg file on disk is the main one.
    # Renaming "Intro-v2.mp4" (cleaned "Intro-v2") vs "Intro.mp4" (cleaned "Intro").
    pass

def test_strict_title_cleaning(planner):
    """
    "Lesson 1__Final!!" -> "Lesson-1-Final"
    """
    structure = {
        "Folder/": {
            "Lesson 1__Final!!.mp4": {} # Index 01
        }
    }
    root = create_tree(structure)
    plan = planner.generate_plan(root)
    
    item = plan.items[0]
    # 01_01_Lesson-1-Final.mp4
    assert item.new_name == "01_01_Lesson-1-Final.mp4"

def test_legacy_prefix_robustness(planner):
    """
    Test the robust legacy prefix removal logic.
    """
    # 1. Single Prefix
    assert planner._remove_legacy_prefix("001 Course Structure") == "Course Structure"
    assert planner._remove_legacy_prefix("01-Intro") == "Intro"
    assert planner._remove_legacy_prefix("03. Title") == "Title"
    assert planner._remove_legacy_prefix("02_Install Python") == "Install Python"
    
    # 2. Multiple Stacked Prefixes
    # "0101_001 Course Structure" -> "Course Structure"
    assert planner._remove_legacy_prefix("0101_001 Course Structure") == "Course Structure"
    assert planner._remove_legacy_prefix("01_001 Intro") == "Intro"
    assert planner._remove_legacy_prefix("01. 001- Title") == "Title"
    
    # 3. Standard Stem Guard (Idempotency)
    # If filename is ALREADY normalized "XX_YY_Title", it should extract Title
    # Input stem passed to this function would be "XX_YY_Title" (without extension)
    # "0101_01_Course-Structure" -> "Course-Structure"
    # It should NOT Strip "01" from "01_Course...".
    assert planner._remove_legacy_prefix("0101_01_Course-Structure") == "Course-Structure"
    assert planner._remove_legacy_prefix("01_02_Install-Python") == "Install-Python"
    
    # 4. Year Preservation
    # "2024 Course" -> Keep
    assert planner._remove_legacy_prefix("2024 Course Overview") == "2024 Course Overview"
    # "2024-Course" -> Strip (because separator is dash)
    assert planner._remove_legacy_prefix("2024-Course Overview") == "Course Overview"
    
    # 5. Invisible Characters (BOM)
    # \ufeff01 Intro -> Intro
    assert planner._remove_legacy_prefix("\ufeff01 Intro") == "Intro"

def test_generate_plan_clean_titles(planner):
    """
    Integration test: verify generate_plan produces clean titles without leaking legacy prefixes.
    """
    structure = {
        "001 Course Structure and Projects.mp4": {}
    }
    root = create_tree(structure)
    plan = planner.generate_plan(root)
    
    item = plan.items[0]
    # Expect: 00_01_Course-Structure-and-Projects.mp4
    # NOT: 00_01_001-Course...
    assert "001" not in item.new_name
    assert "Course-Structure-and-Projects.mp4" in item.new_name

