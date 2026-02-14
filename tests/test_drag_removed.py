import pytest
from PySide6.QtWidgets import QApplication, QAbstractItemView
from PySide6.QtCore import Qt, QMimeData
from PySide6.QtGui import QUndoStack
from core.models import FolderNode, LessonNode, NodeType
from ui.tree_model import CourseTreeModel
from ui.views import EnhancedTreeView

@pytest.fixture
def qapp():
    """Qt Application fixture."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app

@pytest.fixture
def sample_tree():
    """Create a sample tree structure for testing."""
    root = FolderNode(id="root", name="Course", original_path="/course")
    
    section1 = FolderNode(id="s1", name="Section 1", original_path="/course/s1")
    section1._parent = root
    
    lesson1 = LessonNode(id="l1", name="Lesson 1.mp4", original_path="/course/s1/l1.mp4")
    lesson1._parent = section1
    
    lesson2 = LessonNode(id="l2", name="Lesson 2.mp4", original_path="/course/s1/l2.mp4")
    lesson2._parent = section1
    
    section1.children = [lesson1, lesson2]
    root.children = [section1]
    
    return root

def test_treeview_drag_mode_disabled(qapp, sample_tree):
    """Test 1: TreeView dragDropMode == QAbstractItemView.NoDragDrop"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(sample_tree, undo_stack)
    view = EnhancedTreeView()
    view.setModel(model)
    
    assert view.dragDropMode() == QAbstractItemView.NoDragDrop
    assert view.dragEnabled() == False
    assert view.acceptDrops() == False

def test_flags_no_drag_drop(qapp, sample_tree):
    """Test 2: flags() does not contain ItemIsDragEnabled or ItemIsDropEnabled"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(sample_tree, undo_stack)
    
    # Test folder flags
    folder_index = model.index(0, 0)  # Section 1
    folder_flags = model.flags(folder_index)
    
    assert not (folder_flags & Qt.ItemIsDragEnabled)
    assert not (folder_flags & Qt.ItemIsDropEnabled)
    assert folder_flags & Qt.ItemIsEnabled
    assert folder_flags & Qt.ItemIsSelectable
    assert folder_flags & Qt.ItemIsEditable
    
    # Test lesson flags
    lesson_index = model.index(0, 0, folder_index)  # Lesson 1
    lesson_flags = model.flags(lesson_index)
    
    assert not (lesson_flags & Qt.ItemIsDragEnabled)
    assert not (lesson_flags & Qt.ItemIsDropEnabled)
    assert lesson_flags & Qt.ItemIsEnabled
    assert lesson_flags & Qt.ItemIsSelectable
    assert lesson_flags & Qt.ItemIsEditable
    
    # Test root flags
    root_flags = model.flags(model.index(-1, -1))  # Invalid index = root
    assert not (root_flags & Qt.ItemIsDropEnabled)

def test_mime_methods_removed(qapp, sample_tree):
    """Test 3: Verify custom drag-drop MIME methods are not overridden"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(sample_tree, undo_stack)
    
    # Verify our custom MIME type is not present
    mime_types = model.mimeTypes()
    assert 'application/vnd.smartcourse.node_id' not in mime_types
    
    # Verify dropMimeData and supportedDropActions are not defined in OUR class
    # (checking __dict__ to exclude inherited base class methods)
    assert 'dropMimeData' not in CourseTreeModel.__dict__
    assert 'supportedDropActions' not in CourseTreeModel.__dict__
    assert 'supportedDragActions' not in CourseTreeModel.__dict__

def test_button_move_up_works(qapp, sample_tree):
    """Test 4: Button-based move up still works"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(sample_tree, undo_stack)
    
    # Get lesson 2
    section_index = model.index(0, 0)
    lesson2_index = model.index(1, 0, section_index)
    
    # Verify initial order
    assert model.data(model.index(0, 0, section_index)) == "Lesson 1.mp4"
    assert model.data(model.index(1, 0, section_index)) == "Lesson 2.mp4"
    
    # Move lesson 2 up
    result = model.move_up(lesson2_index)
    assert result == True
    
    # Verify new order
    assert model.data(model.index(0, 0, section_index)) == "Lesson 2.mp4"
    assert model.data(model.index(1, 0, section_index)) == "Lesson 1.mp4"

def test_button_move_down_works(qapp, sample_tree):
    """Test 5: Button-based move down still works"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(sample_tree, undo_stack)
    
    # Get lesson 1
    section_index = model.index(0, 0)
    lesson1_index = model.index(0, 0, section_index)
    
    # Verify initial order
    assert model.data(model.index(0, 0, section_index)) == "Lesson 1.mp4"
    assert model.data(model.index(1, 0, section_index)) == "Lesson 2.mp4"
    
    # Move lesson 1 down
    result = model.move_down(lesson1_index)
    assert result == True
    
    # Verify new order
    assert model.data(model.index(0, 0, section_index)) == "Lesson 2.mp4"
    assert model.data(model.index(1, 0, section_index)) == "Lesson 1.mp4"

def test_undo_after_button_move(qapp, sample_tree):
    """Test 6: Undo/Redo works after button move"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(sample_tree, undo_stack)
    
    section_index = model.index(0, 0)
    lesson2_index = model.index(1, 0, section_index)
    
    # Initial state
    assert model.data(model.index(0, 0, section_index)) == "Lesson 1.mp4"
    assert model.data(model.index(1, 0, section_index)) == "Lesson 2.mp4"
    
    # Move up
    model.move_up(lesson2_index)
    assert model.data(model.index(0, 0, section_index)) == "Lesson 2.mp4"
    
    # Undo
    undo_stack.undo()
    assert model.data(model.index(0, 0, section_index)) == "Lesson 1.mp4"
    assert model.data(model.index(1, 0, section_index)) == "Lesson 2.mp4"
    
    # Redo
    undo_stack.redo()
    assert model.data(model.index(0, 0, section_index)) == "Lesson 2.mp4"
    assert model.data(model.index(1, 0, section_index)) == "Lesson 1.mp4"

def test_move_boundaries(qapp, sample_tree):
    """Test 7: Move operations respect boundaries"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(sample_tree, undo_stack)
    
    section_index = model.index(0, 0)
    
    # Try to move first item up (should fail)
    lesson1_index = model.index(0, 0, section_index)
    result = model.move_up(lesson1_index)
    assert result == False
    
    # Try to move last item down (should fail)
    lesson2_index = model.index(1, 0, section_index)
    result = model.move_down(lesson2_index)
    assert result == False
