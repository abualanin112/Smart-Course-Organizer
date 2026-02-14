import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QUndoStack
from core.models import FolderNode, LessonNode, NodeType
from ui.tree_model import CourseTreeModel

@pytest.fixture
def qapp():
    """Qt Application fixture."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app

@pytest.fixture
def simple_tree():
    """Create tree: Root/Section/[A, B, C]"""
    root = FolderNode(id="root", name="Course", original_path="/course")
    section = FolderNode(id="s1", name="Section 1", original_path="/course/s1")
    section._parent = root
    
    lesson_a = LessonNode(id="a", name="A.mp4", original_path="/course/s1/a.mp4")
    lesson_a._parent = section
    lesson_b = LessonNode(id="b", name="B.mp4", original_path="/course/s1/b.mp4")
    lesson_b._parent = section
    lesson_c = LessonNode(id="c", name="C.mp4", original_path="/course/s1/c.mp4")
    lesson_c._parent = section
    
    section.children = [lesson_a, lesson_b, lesson_c]
    root.children = [section]
    
    return root

@pytest.fixture
def root_level_tree():
    """Create tree: Root/[Folder1, Folder2]"""
    root = FolderNode(id="root", name="Course", original_path="/course")
    
    folder1 = FolderNode(id="f1", name="Folder1", original_path="/course/f1")
    folder1._parent = root
    folder1.children = []
    
    folder2 = FolderNode(id="f2", name="Folder2", original_path="/course/f2")
    folder2._parent = root
    folder2.children = []
    
    root.children = [folder1, folder2]
    
    return root

def test_move_up_no_op_when_first(qapp, simple_tree):
    """Test 1: MoveUp_NoOp_WhenFirst - Moving first item up returns False"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(simple_tree, undo_stack)
    
    # Get first lesson (A)
    section_index = model.index(0, 0)
    lesson_a_index = model.index(0, 0, section_index)
    
    # Verify initial order
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "B.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"
    
    # Try to move first item up
    result = model.move_up(lesson_a_index)
    
    # Should return False
    assert result == False
    
    # Order should remain unchanged
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "B.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"

def test_move_down_works(qapp, simple_tree):
    """Test 2: MoveDown_Works - B moves down, becomes [A, C, B]"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(simple_tree, undo_stack)
    
    section_index = model.index(0, 0)
    lesson_b_index = model.index(1, 0, section_index)
    
    # Initial order: [A, B, C]
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "B.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"
    
    # Move B down
    result = model.move_down(lesson_b_index)
    assert result == True
    
    # New order: [A, C, B]
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "C.mp4"
    assert model.data(model.index(2, 0, section_index)) == "B.mp4"
    
    # Undo
    undo_stack.undo()
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "B.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"
    
    # Redo
    undo_stack.redo()
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "C.mp4"
    assert model.data(model.index(2, 0, section_index)) == "B.mp4"

def test_move_up_works(qapp, simple_tree):
    """Test 3: MoveUp_Works - B moves up, becomes [B, A, C]"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(simple_tree, undo_stack)
    
    section_index = model.index(0, 0)
    lesson_b_index = model.index(1, 0, section_index)
    
    # Initial order: [A, B, C]
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "B.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"
    
    # Move B up
    result = model.move_up(lesson_b_index)
    assert result == True
    
    # New order: [B, A, C]
    assert model.data(model.index(0, 0, section_index)) == "B.mp4"
    assert model.data(model.index(1, 0, section_index)) == "A.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"
    
    # Undo
    undo_stack.undo()
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "B.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"
    
    # Redo
    undo_stack.redo()
    assert model.data(model.index(0, 0, section_index)) == "B.mp4"
    assert model.data(model.index(1, 0, section_index)) == "A.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"

def test_move_down_no_op_when_last(qapp, simple_tree):
    """Test 4: MoveDown_NoOp_WhenLast - Moving last item down returns False"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(simple_tree, undo_stack)
    
    section_index = model.index(0, 0)
    lesson_c_index = model.index(2, 0, section_index)
    
    # Initial order
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "B.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"
    
    # Try to move last item down
    result = model.move_down(lesson_c_index)
    
    # Should return False
    assert result == False
    
    # Order unchanged
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "B.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"

def test_root_level_reorder(qapp, root_level_tree):
    """Test 5: RootLevel_Reorder - Move Folder2 up to become [Folder2, Folder1]"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(root_level_tree, undo_stack)
    
    # Get folder indices (root children)
    folder1_index = model.index(0, 0)
    folder2_index = model.index(1, 0)
    
    # Initial order: [Folder1, Folder2]
    assert model.data(folder1_index) == "Folder1"
    assert model.data(folder2_index) == "Folder2"
    
    # Move Folder2 up
    result = model.move_up(folder2_index)
    assert result == True
    
    # New order: [Folder2, Folder1]
    assert model.data(model.index(0, 0)) == "Folder2"
    assert model.data(model.index(1, 0)) == "Folder1"
    
    # Undo
    undo_stack.undo()
    assert model.data(model.index(0, 0)) == "Folder1"
    assert model.data(model.index(1, 0)) == "Folder2"
    
    # Redo
    undo_stack.redo()
    assert model.data(model.index(0, 0)) == "Folder2"
    assert model.data(model.index(1, 0)) == "Folder1"

def test_multiple_moves_with_undo_stack(qapp, simple_tree):
    """Test 6: Multiple moves create separate undo commands"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(simple_tree, undo_stack)
    
    section_index = model.index(0, 0)
    
    # Initial: [A, B, C]
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    
    # Move B up -> [B, A, C]
    model.move_up(model.index(1, 0, section_index))
    assert model.data(model.index(0, 0, section_index)) == "B.mp4"
    
    # Move C up -> [B, C, A]
    model.move_up(model.index(2, 0, section_index))
    assert model.data(model.index(1, 0, section_index)) == "C.mp4"
    
    # Undo once -> [B, A, C]
    undo_stack.undo()
    assert model.data(model.index(1, 0, section_index)) == "A.mp4"
    
    # Undo again -> [A, B, C]
    undo_stack.undo()
    assert model.data(model.index(0, 0, section_index)) == "A.mp4"
    assert model.data(model.index(1, 0, section_index)) == "B.mp4"
    assert model.data(model.index(2, 0, section_index)) == "C.mp4"

def test_invalid_index_returns_false(qapp, simple_tree):
    """Test 7: Moving an invalid index returns False"""
    undo_stack = QUndoStack()
    model = CourseTreeModel(simple_tree, undo_stack)
    
    from PySide6.QtCore import QModelIndex
    invalid_index = QModelIndex()
    
    result_up = model.move_up(invalid_index)
    result_down = model.move_down(invalid_index)
    
    assert result_up == False
    assert result_down == False
