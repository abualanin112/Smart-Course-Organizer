from PySide6.QtGui import QUndoCommand
from PySide6.QtCore import Qt

class RenameCommand(QUndoCommand):
    def __init__(self, model, index, old_name, new_name):
        super().__init__(f"Rename to {new_name}")
        self.model = model
        self.index = index
        self.old_name = old_name
        self.new_name = new_name

    def redo(self):
        # We need to call the internal method to avoid infinite loop if setData pushes command
        self.model._set_display_title(self.index, self.new_name)

    def undo(self):
        self.model._set_display_title(self.index, self.old_name)


class MoveNodeCommand(QUndoCommand):
    def __init__(self, model, node, old_parent, old_row, new_parent, new_row):
        super().__init__(f"Move {node.display_title}")
        self.model = model
        self.node = node
        self.old_parent = old_parent
        self.old_row = old_row
        self.new_parent = new_parent
        self.new_row = new_row

    def redo(self):
        self.model._move_node_internal(self.node, self.new_parent, self.new_row)

    def undo(self):
        # When moving back, we need to be careful if old_row is valid
        # Actually, we should just use the same internal move logic
        self.model._move_node_internal(self.node, self.old_parent, self.old_row)
