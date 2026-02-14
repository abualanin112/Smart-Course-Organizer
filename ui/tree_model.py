from PySide6.QtCore import QAbstractItemModel, QModelIndex, Qt
from PySide6.QtGui import QUndoStack
from core.models import FolderNode, LessonNode, NodeType, Node
from ui.commands import RenameCommand, MoveNodeCommand

class CourseTreeModel(QAbstractItemModel):
    def __init__(self, root_node: FolderNode, undo_stack: QUndoStack = None, parent=None):
        super().__init__(parent)
        self.root_node = root_node
        self.undo_stack = undo_stack

    def index(self, row, column, parent=QModelIndex()):
        if not self.hasIndex(row, column, parent):
            return QModelIndex()

        parent_node = self.node_from_index(parent)
        if row < len(parent_node.children):
            return self.createIndex(row, column, parent_node.children[row])
        return QModelIndex()

    def parent(self, index):
        if not index.isValid():
            return QModelIndex()

        child_node = index.internalPointer()
        if not child_node or child_node == self.root_node:
            return QModelIndex()
        
        parent_node = getattr(child_node, '_parent', None)
        if not parent_node or parent_node == self.root_node:
            return QModelIndex()
            
        # Find row of parent_node in ITS parent
        grandparent = getattr(parent_node, '_parent', None)
        if not grandparent:
            return QModelIndex() # parent is root
            
        try:
            row = grandparent.children.index(parent_node)
            return self.createIndex(row, 0, parent_node)
        except ValueError:
            return QModelIndex()

    def rowCount(self, parent=QModelIndex()):
        parent_node = self.node_from_index(parent)
        return len(parent_node.children) if isinstance(parent_node, FolderNode) else 0

    def columnCount(self, parent=QModelIndex()):
        return 1

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None

        node = index.internalPointer()

        if role == Qt.DisplayRole or role == Qt.EditRole:
            return node.display_title if node.display_title else node.name
        elif role == Qt.ToolTipRole:
            return f"Original: {node.name}\nPath: {node.original_path}"
        elif role == Qt.DecorationRole:
            pass
        return None

    def setData(self, index, value, role=Qt.EditRole):
        if not index.isValid() or role != Qt.EditRole:
            return False

        node = index.internalPointer()
        old_value = node.display_title
        
        if old_value == value:
            return False

        if self.undo_stack:
            cmd = RenameCommand(self, index, old_value, value)
            self.undo_stack.push(cmd)
            return True
        else:
            return self._set_display_title(index, value)

    def _set_display_title(self, index, value):
        if not index.isValid(): return False
        node = index.internalPointer()
        node.display_title = value
        self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.EditRole])
        return True

    def node_from_index(self, index):
        if index.isValid():
            return index.internalPointer()
        return self.root_node

    def flags(self, index):
        """
        Flags without drag-drop support.
        Items are selectable and editable only.
        """
        if not index.isValid():
            return Qt.ItemIsEnabled
        
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsEditable

    # --- Move Logic (Button-based only) ---
    
    def move_up(self, index):
        """Move node up within its parent (via button)."""
        if not index.isValid():
            return False
            
        node = index.internalPointer()
        parent_node = getattr(node, '_parent', None)
        if not parent_node:
            return False
            
        try:
            current_row = parent_node.children.index(node)
            if current_row <= 0:
                return False
                
            target_row = current_row - 1
            
            if self.undo_stack:
                cmd = MoveNodeCommand(self, node, parent_node, current_row, parent_node, target_row)
                self.undo_stack.push(cmd)
            else:
                self._move_node_internal(node, parent_node, target_row)
                
            return True
        except ValueError:
            return False
            
    def move_down(self, index):
        """Move node down within its parent (via button)."""
        if not index.isValid():
            return False
            
        node = index.internalPointer()
        parent_node = getattr(node, '_parent', None)
        if not parent_node:
            return False
            
        try:
            current_row = parent_node.children.index(node)
            if current_row >= len(parent_node.children) - 1:
                return False
                
            target_row = current_row + 1
            
            # When moving down, we need to adjust because removal happens first
            if self.undo_stack:
                cmd = MoveNodeCommand(self, node, parent_node, current_row, parent_node, target_row)
                self.undo_stack.push(cmd)
            else:
                self._move_node_internal(node, parent_node, target_row)
                
            return True
        except ValueError:
            return False

    def _move_node_internal(self, item, target_parent, row):
        """Internal move logic used by MoveNodeCommand."""
        old_parent = getattr(item, '_parent', None)
        if not old_parent: return

        try:
            current_parent_index = self.index_from_node(old_parent)
            current_row = old_parent.children.index(item)
            
            self.beginRemoveRows(current_parent_index, current_row, current_row)
            old_parent.children.remove(item)
            self.endRemoveRows()
            
            target_parent_index = self.index_from_node(target_parent)
            self.beginInsertRows(target_parent_index, row, row)
            target_parent.children.insert(row, item)
            item._parent = target_parent
            item.parent_id = target_parent.id
            self.endInsertRows()
        except ValueError:
            pass

    def find_node_by_id(self, node_id, current_node):
        if current_node.id == node_id:
            return current_node
        
        if isinstance(current_node, FolderNode):
            for child in current_node.children:
                found = self.find_node_by_id(node_id, child)
                if found:
                    return found
        return None

    def is_descendant(self, node, potential_ancestor):
        if node == potential_ancestor:
            return True
        parent = getattr(node, '_parent', None)
        if parent:
            return self.is_descendant(parent, potential_ancestor)
        return False

    def index_from_node(self, node):
        if node == self.root_node:
            return QModelIndex()
        
        parent = getattr(node, '_parent', None)
        if not parent:
            return QModelIndex()
            
        try:
            row = parent.children.index(node)
            return self.createIndex(row, 0, node)
        except ValueError:
            return QModelIndex()
            
    def set_root(self, root_node):
        self.beginResetModel()
        self.root_node = root_node
        self._inject_parents(self.root_node)
        self.endResetModel()

    def _inject_parents(self, parent):
        if isinstance(parent, FolderNode):
            for child in parent.children:
                child._parent = parent
                self._inject_parents(child)
