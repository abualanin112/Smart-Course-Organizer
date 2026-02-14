import os
import shutil
import pytest
import sqlite3
import json
from core.models import FolderNode, LessonNode, NodeType, RenamePlan, RenameStatus, RenameItem
from core.scanner import CourseScanner
from core.planner import RenamePlanner
from core.executor import RenameExecutor
from core.undo import UndoManager
from core.cleaning import NameCleaner
from core.conflicts import ConflictDetector
from core.cleanup import CleanupManager
from core.session import SessionManager
from infra.fs import FileSystemAdapter
from infra.storage import StorageAdapter
from infra.config import ConfigManager

# Helper to create a test directory structure
@pytest.fixture
def test_dir(tmp_path):
    root = tmp_path / "CourseRoot"
    root.mkdir()
    
    # Structure:
    # CourseRoot/
    #   Chapter 1/
    #     [1080p] Intro.mp4
    #     Project Files.zip
    #   Chapter 2 - Advanced/
    #     Lesson 1.mp4
    #     Lesson 2 (Final).mov
    
    ch1 = root / "Chapter 1"
    ch1.mkdir()
    (ch1 / "[1080p] Intro.mp4").touch()
    (ch1 / "Project Files.zip").touch()
    
    ch2 = root / "Chapter 2 - Advanced"
    ch2.mkdir()
    (ch2 / "Lesson 1.mp4").touch()
    (ch2 / "Lesson 2 (Final).mov").touch()
    
    return root

@pytest.fixture
def clean_db(tmp_path):
    db_path = tmp_path / "test_history.db"
    return str(db_path)

@pytest.fixture
def config_manager(tmp_path):
    config_path = tmp_path / "test_config.yaml"
    cm = ConfigManager(str(config_path))
    # Setup defaults for test
    cm.set("cleaning.junk_patterns", [r"\[.*?\]", r"\(.*?\)"])
    cm.set("cleaning.replace_spaces", True)
    cm.set("cleaning.space_replacement", "_")
    cm.set("naming.default_template", "{chapter:02d}_{lesson:02d}_{title}")
    return cm

def test_full_workflow(test_dir, clean_db, config_manager):
    fs = FileSystemAdapter()
    storage = StorageAdapter(clean_db)
    cleaner = NameCleaner(config_manager)
    conflict_detector = ConflictDetector()
    scanner = CourseScanner(fs)
    planner = RenamePlanner(config_manager, cleaner, conflict_detector)
    cleanup_manager = CleanupManager(fs)
    executor = RenameExecutor(fs, storage, cleanup_manager)
    undo_manager = UndoManager(storage, fs)
    session_manager = SessionManager(str(test_dir / "session.json"))

    print(f"\nTesting on: {test_dir}")

    # 1. Scan
    root_node = scanner.scan(str(test_dir))
    assert root_node.name == "CourseRoot"
    assert len(root_node.children) == 2 # Chapter 1, Chapter 2
    
    # Verify Sorting (Natural Sort)
    ch1 = root_node.children[0]
    ch2 = root_node.children[1]
    assert ch1.name == "Chapter 1"
    assert ch2.name == "Chapter 2 - Advanced"
    
    # 2. Plan
    plan = planner.generate_plan(root_node)
    
    # Analyze Plan Items
    # Expected changes:
    # "Chapter 1" -> "01_Chapter_1" (if folder renaming is enabled? default planner logic implies it)
    # Actually, planner logic uses `_generate_name`.
    # Let's see what `_generate_name` produces for folders.
    # If folder logic is same, it uses indices.
    
    # Note: `RenamePlanner._traverse` iterates children.
    # It assigns index.
    # Chapter 1 is index 1 of Root (index 0 implies Root?)
    # Root has no parent indices.
    # So `parent_indices` for Chapter 1 is []. `index` is 1.
    # `path_index_chain` = "1"
    # `chapter` = 0 (default fallback)
    
    # Template: "{chapter:02d}_{lesson:02d}_{title}"
    # Context for Chapter 1: chapter=0, lesson=1, title="Chapter_1"
    # Result: "00_01_Chapter_1"
    
    # Is this desired? Maybe.
    # The default template seems geared towards Lessons.
    # But for now, let's just verify it generates *something* consistent or check for Lesson renames.
    
    # Check Lesson "Intro.mp4" in Chapter 1
    # Parent (Chapter 1) indices: [1]
    # Lesson index: 1 (it's the first child? No, "Project Files.zip" comes after? or before?)
    # "[1080p] Intro.mp4" vs "Project Files.zip" -> I comes before P.
    # So Intro is index 1.
    
    # Context: chapter=1, lesson=1, title="Intro" (junk cleaned)
    # Result: "01_01_Intro.mp4"
    
    intro_item = next((i for i in plan.items if "Intro.mp4" in i.original_name), None)
    assert intro_item is not None
    # Project Files starts with P, [1080p] starts with [. P < [ in ASCII? 
    # Actually P (80) < [ (91). So Project Files is 1, Intro is 2.
    assert intro_item.new_name == "01_02_Intro.mp4"
    assert intro_item.status == RenameStatus.OK

    # 3. Session Save/Load
    session_manager.save_session(root_node)
    assert (test_dir / "session.json").exists()
    
    loaded_node = session_manager.load_session()
    assert loaded_node is not None
    assert loaded_node.name == root_node.name
    assert len(loaded_node.children) == len(root_node.children)

    # 4. Execute
    success = executor.execute_plan(plan)
    assert success
    
    # Verify File System
    # Intro is index 2, so 01_02_Intro.mp4
    # Folder Chapter 1 is index 1, so 00_01_Chapter_1
    
    # We need to construct the expected path based on how planner renames folders.
    # Root is index 0. Chapter 1 is index 1 of Root.
    # Planner uses separate index counters for folders and lessons.
    
    assert os.path.exists(intro_item.new_path)
    assert not os.path.exists(intro_item.original_path)
    
    # 5. Undo
    undo_success = undo_manager.undo_last_operation()
    assert undo_success
    
    # Verify rollback
    assert os.path.exists(intro_item.original_path)
    assert not os.path.exists(intro_item.new_path)

def test_conflict_detection(test_dir):
    conflict_detector = ConflictDetector()
    
    # Create two items mapping to same path
    item1 = RenameItem("id1", "A.mp4", "Target.mp4", "src/A.mp4", "out/Target.mp4")
    item2 = RenameItem("id2", "B.mp4", "Target.mp4", "src/B.mp4", "out/Target.mp4")
    
    items = conflict_detector.validate_plan([item1, item2])
    
    assert item1.status == RenameStatus.CONFLICT
    assert item2.status == RenameStatus.CONFLICT
    assert "Duplicate" in item1.error_message

def test_cleaning_rules(config_manager):
    cleaner = NameCleaner(config_manager)
    
    # Config has junk: [r"\[.*?\]"]
    name = "[Course] PySide6 Tutorial [2024]"
    cleaned = cleaner.clean(name)
    assert cleaned == "PySide6_Tutorial" # Spaces -> _

