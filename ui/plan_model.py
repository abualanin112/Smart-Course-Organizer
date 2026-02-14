from PySide6.QtCore import QAbstractTableModel, Qt
from PySide6.QtGui import QColor, QBrush
from core.models import RenamePlan, RenameItem, RenameStatus
from typing import List

class PlanTableModel(QAbstractTableModel):
    HEADERS = ["Status", "Original Name", "New Name", "Message"]

    def __init__(self, plan: RenamePlan = None, parent=None):
        super().__init__(parent)
        self.plan = plan or RenamePlan(root_path="")
        self.items = self.plan.items

    def rowCount(self, parent=None):
        return len(self.items)

    def columnCount(self, parent=None):
        return len(self.HEADERS)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None

        item = self.items[index.row()]
        col = index.column()

        if role == Qt.DisplayRole:
            if col == 0:
                return item.status.value
            elif col == 1:
                return item.original_name
            elif col == 2:
                return item.new_name
            elif col == 3:
                return item.error_message or ""

        elif role == Qt.BackgroundRole:
            if item.status == RenameStatus.CONFLICT or item.status == RenameStatus.INVALID:
                return QBrush(QColor(100, 0, 0, 100)) # Reddish
            elif item.status == RenameStatus.OK:
                return QBrush(QColor(0, 100, 0, 50)) # Greenish

        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.HEADERS[section]
        return None

    def set_plan(self, plan: RenamePlan):
        self.beginResetModel()
        self.plan = plan
        self.items = plan.items
        self.endResetModel()
        
    def get_items(self) -> List[RenameItem]:
        return self.items
