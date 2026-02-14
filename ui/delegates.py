from PySide6.QtWidgets import QStyledItemDelegate, QLineEdit, QApplication, QStyle
from PySide6.QtGui import QDrag
from PySide6.QtCore import Qt, QEvent, Signal

class DraggableLineEdit(QLineEdit):
    def __init__(self, parent=None, handle_width=30):
        super().__init__(parent)
        self.handle_width = handle_width
        self._dragging = False
        self._start_pos = None

    def mousePressEvent(self, event):
        if event.pos().x() < self.handle_width:
            # Click is in handle region. 
            # Highlight to show it's active
            self.setStyleSheet(f"border-left: {self.handle_width}px solid #4a90e2;") # Blue tint on handle
            
            # We want to initiate drag from the View, not edit.
            # But the View won't see this event because we are a child widget.
            # We must forward it or trigger the view's drag logic.
            # However, QAbstractItemView handles drag on mouseMove.
            # So we store state and ignore this event for editing purposes.
            self._start_pos = event.pos()
            # Don't call super() to prevent cursor placement/focus
            
            # Forward to parent (Viewport -> TreeView)?
            # Better: Let the TreeView know we want to drag this index.
            # But standard Qt Drag & Drop relies on the View getting the events.
            # If we ignore event? event.ignore() -> propagates to parent.
            event.ignore() 
        else:
            # Normal edit behavior
            super().mousePressEvent(event)
            event.accept() # Prevent propagation to View which might interpret as drag start or row selection toggle

    def mouseMoveEvent(self, event):
        if self._start_pos:
            # Check drag distance
            if (event.pos() - self._start_pos).manhattanLength() > QApplication.startDragDistance():
                # Start Drag Manually
                # Find the properties needed for QDrag
                
                # 1. Get the View (QTreeView)
                # The editor is usually a child of the viewport
                viewport = self.parent()
                view = viewport.parent() if viewport else None
                
                # Validate it is indeed a QAbstractItemView/QTreeView
                if view and hasattr(view, 'model'):
                    # 2. Get the Index
                    # We can map the center of this widget to the viewport to find the index
                    center_pos = self.mapTo(viewport, self.rect().center())
                    index = view.indexAt(center_pos)
                    
                    if index.isValid():
                        # 3. Create Drag Object
                        drag = QDrag(view)
                        mime_data = view.model().mimeData([index])
                        drag.setMimeData(mime_data)
                        
                        # Set Pixmap for visual feedback (screenshot of the row?)
                        # Basic pixmap or just let generic one show
                        # drag.setPixmap(...) 
                        # drag.setHotSpot(...)

                        # 4. Execute Drag
                        # This blocks until drop is completed or cancelled
                        self._dragging = True
                        drag.exec_(Qt.MoveAction)
                        self._dragging = False
                        
                        self._start_pos = None # Reset
                        
                        # Stop processing this event, drag is done
                        return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._start_pos = None
        self.setStyleSheet("") # Reset style
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        # Override to prevent 'Enter' from propagating to QTreeView, which might interpret it as "Edit Next" or similar
        if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
            # Commit data and clear focus
            self.editingFinished.emit()
            self.clearFocus() 
            event.accept() 
        else:
            super().keyPressEvent(event)


class PersistentNameDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)

    def createEditor(self, parent, option, index):
        # Use our custom Draggable LineEdit
        editor = DraggableLineEdit(parent, handle_width=30)
        editor.setFrame(False) 
        
        # Increase font size for editor
        font = editor.font()
        font.setPointSize(11) # Larger font
        editor.setFont(font)
        
        # Connect commit signal
        editor.editingFinished.connect(self.commitAndCloseEditor)
        return editor

    def paint(self, painter, option, index):
        # Draw standard background (selection, focus, etc.)
        widget = option.widget
        style = widget.style() if widget else QApplication.style()
        style.drawPrimitive(QStyle.PE_PanelItemViewItem, option, painter, widget)
        
        # Draw Drag Handle Icon (:: ::)
        handle_rect = option.rect
        handle_width = 30 
        
        painter.save()
        
        # Draw Handle Dots
        if option.state & QStyle.State_Selected:
             painter.setPen(Qt.white)
        else:
             painter.setPen(Qt.gray)
             
        mid_y = handle_rect.center().y()
        left_x = handle_rect.left() + 8
        
        # 6 dots
        painter.drawPoint(left_x, mid_y - 4)
        painter.drawPoint(left_x + 4, mid_y - 4)
        painter.drawPoint(left_x, mid_y)
        painter.drawPoint(left_x + 4, mid_y)
        painter.drawPoint(left_x, mid_y + 4)
        painter.drawPoint(left_x + 4, mid_y + 4)
        
        painter.restore()
        
        # Fallback: Draw Text if editor is NOT open or hidden
        view = option.widget
        editor_open = False
        if hasattr(view, "isPersistentEditorOpen"):
             editor_open = view.isPersistentEditorOpen(index)
        
        if not editor_open:
            # Draw text manually respecting the handle offset
            text = index.data(Qt.DisplayRole)
            if text:
                text_rect = option.rect.adjusted(handle_width + 4, 0, 0, 0)
                font = option.font
                font.setPointSize(11) # Larger font
                painter.save()
                painter.setFont(font)
                if option.state & QStyle.State_Selected:
                    painter.setPen(option.palette.highlightedText().color())
                else:
                    painter.setPen(option.palette.text().color())
                
                # Align text vertically center
                painter.drawText(text_rect, Qt.AlignLeft | Qt.AlignVCenter, text)
                painter.restore()

    def updateEditorGeometry(self, editor, option, index):
        # Reserve space for drag handle on the left
        rect = option.rect
        handle_width = 30
        # Adjust geometry: shift x by handle_width, reduce width by handle_width
        editor.setGeometry(rect.adjusted(handle_width, 0, 0, 0))

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        size.setHeight(40) # Larger row height
        return size

    def setEditorData(self, editor, index):
        text = index.model().data(index, Qt.EditRole)
        editor.setText(text)

    def setModelData(self, editor, model, index):
        text = editor.text()
        model.setData(index, text, Qt.EditRole)

    def commitAndCloseEditor(self):
        editor = self.sender()
        if isinstance(editor, QLineEdit):
            self.commitData.emit(editor)
            # Do NOT close editor, it's persistent.
            # self.closeEditor.emit(editor) 
            editor.clearFocus() # Ensure focus is lost so we don't trigger again inappropriately
            pass
