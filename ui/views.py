from PySide6.QtWidgets import QTreeView, QAbstractItemView
from PySide6.QtCore import QModelIndex, Qt

class EnhancedTreeView(QTreeView):
    """
    Simplified TreeView without drag-and-drop.
    Move operations handled exclusively via Move Up/Down buttons.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        # Explicitly disable drag-and-drop
        self.setDragDropMode(QAbstractItemView.NoDragDrop)
        self.setDragEnabled(False)
        self.setAcceptDrops(False)
