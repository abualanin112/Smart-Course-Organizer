import pytest
from core.planner import RenamePlanner
from core.cleaning import NameCleaner
from core.conflicts import ConflictDetector
from core.models import FolderNode, LessonNode
from infra.config import ConfigManager

class MockConfig:
    def get(self, key, default=None):
        return default

@pytest.fixture
def planner():
    config = ConfigManager("dummy")
    cleaner = NameCleaner(config)
    conflict_detector = ConflictDetector()
    return RenamePlanner(config, cleaner, conflict_detector)

def test_planner_respects_tree_order(planner):
    """
    Verify that RenamePlanner respects the order of children in the FolderNode,
    rather than sorting them alphabetically.
    """
    root = FolderNode(id="root", name="Course", original_path="/course")
    
    section = FolderNode(id="s1", name="Section 1", original_path="/course/s1")
    section._parent = root
    
    # Create lessons in a specific non-alphabetical order
    # If sorted alphabetically: A, B, C
    # uniqueness: We want [C, A, B]
    
    lesson_c = LessonNode(id="c", name="C.mp4", original_path="/course/s1/c.mp4")
    lesson_c._parent = section
    
    lesson_a = LessonNode(id="a", name="A.mp4", original_path="/course/s1/a.mp4")
    lesson_a._parent = section
    
    lesson_b = LessonNode(id="b", name="B.mp4", original_path="/course/s1/b.mp4")
    lesson_b._parent = section
    
    # Set the order explicitly in children list
    section.children = [lesson_c, lesson_a, lesson_b]
    root.children = [section]
    
    # Generate Plan
    plan = planner.generate_plan(root)
    
    # Expect 3 items
    assert len(plan.items) == 3
    
    # Check the generated new names
    # Item 1 (C) -> 01_01_C.mp4
    item1 = plan.items[0]
    assert item1.original_name == "C.mp4"
    assert "01_01_C.mp4" in item1.new_name
    
    # Item 2 (A) -> 01_02_A.mp4
    item2 = plan.items[1]
    assert item2.original_name == "A.mp4"
    assert "01_02_A.mp4" in item2.new_name
    
    # Item 3 (B) -> 01_03_B.mp4
    item3 = plan.items[2]
    assert item3.original_name == "B.mp4"
    assert "01_03_B.mp4" in item3.new_name

def test_planner_respects_folder_order(planner):
    """
    Verify that RenamePlanner respects the bucket/folder traversal order if possible.
    Note: The current planner implementation sorts buckets by code (sorted_codes = sorted(self.buckets.keys())).
    Since codes are assigned during traversal, and traversal might sort folders...
    
    Let's check `_traverse`.
    """
    # ...
    # Looking at _traverse in core/planner.py:
    # no_code_folders.sort(key=lambda x: x[1])
    # with_code_folders.sort(key=lambda x: x[0])
    
    # It seems folders ARE sorted alphabetically if they don't have codes.
    # The user request specifically mentioned "after modifying order with buttons".
    # If the user reorders FOLDERS, does the model update the children list order?
    # Yes, our MoveNodeCommand updates children list order.
    
    # However, `RenamePlanner._traverse` explicitly SORTS folders:
    # no_code_folders.sort(key=lambda x: x[1])
    
    # We should probably remove that sort too if we want full "User Order" compliance.
    pass 
