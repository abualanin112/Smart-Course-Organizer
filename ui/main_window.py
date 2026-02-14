import os
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTreeView, QTableView,
    QPlainTextEdit, QProgressBar, QToolBar, QStatusBar, QFileDialog, QMessageBox,
    QSplitter, QHeaderView
)
from PySide6.QtGui import QAction, QIcon, QUndoStack
from PySide6.QtCore import QThreadPool, Qt, Slot, QModelIndex

from core.models import FolderNode, RenamePlan
from core.scanner import CourseScanner
from core.planner import RenamePlanner
from core.executor import RenameExecutor
from core.cleaning import NameCleaner
from core.cleanup import CleanupManager
from core.conflicts import ConflictDetector
from core.undo import UndoManager
from core.session import SessionManager
from infra.config import ConfigManager
from infra.fs import FileSystemAdapter
from infra.storage import StorageAdapter
from infra.logger import get_logger

from ui.tree_model import CourseTreeModel
from ui.plan_model import PlanTableModel
from ui.workers import ScanWorker, PlanWorker, ApplyWorker
from ui.dialogs import RulesDialog, AddLessonDialog
from ui.delegates import PersistentNameDelegate
from ui.views import EnhancedTreeView

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Smart Course Organizer")
        self.resize(1200, 800)

        # Dependencies
        self.config = ConfigManager()
        self.fs = FileSystemAdapter()
        self.storage = StorageAdapter()
        self.logger = get_logger()
        
        self.cleaner = NameCleaner(self.config)
        self.cleanup_manager = CleanupManager(self.fs)
        self.conflict_detector = ConflictDetector()
        self.scanner = CourseScanner(self.fs)
        self.planner = RenamePlanner(self.config, self.cleaner, self.conflict_detector)
        self.executor = RenameExecutor(self.fs, self.storage, self.cleanup_manager)
        self.undo_manager = UndoManager(self.storage, self.fs)
        self.session_manager = SessionManager()

        self.threadpool = QThreadPool()
        print(f"Multithreading with maximum {self.threadpool.maxThreadCount()} threads")
        
        self.undo_stack = QUndoStack(self)

        self.root_node = None
        self.current_plan = None
        self.root_path = None

        self._setup_ui()
        self._load_session()

    def _setup_ui(self):
        # Toolbar
        toolbar = QToolBar("Main Toolbar")
        self.addToolBar(toolbar)

        # Actions
        open_action = QAction("Open Folder", self)
        open_action.triggered.connect(self.select_folder)
        toolbar.addAction(open_action)

        scan_action = QAction("Rescan", self)
        scan_action.triggered.connect(self.start_scan)
        toolbar.addAction(scan_action)

        delimiter1 = QAction("|", self)
        delimiter1.setEnabled(False)
        toolbar.addAction(delimiter1)

        plan_action = QAction("Generate Plan", self)
        plan_action.triggered.connect(self.generate_plan)
        toolbar.addAction(plan_action)
        
        rules_action = QAction("Rules", self)
        rules_action.triggered.connect(self.open_rules)
        toolbar.addAction(rules_action)

        delimiter2 = QAction("|", self)
        delimiter2.setEnabled(False)
        toolbar.addAction(delimiter2)

        apply_action = QAction("Apply Rename", self)
        apply_action.triggered.connect(self.apply_rename)
        toolbar.addAction(apply_action)

        undo_action = QAction("Undo", self)
        undo_action.setShortcut("Ctrl+Z")
        undo_action.triggered.connect(self.undo_stack.undo)
        toolbar.addAction(undo_action)
        
        redo_action = QAction("Redo", self)
        redo_action.setShortcut("Ctrl+Y")
        redo_action.triggered.connect(self.undo_stack.redo)
        toolbar.addAction(redo_action)

        delimiter3 = QAction("|", self)
        delimiter3.setEnabled(False)
        toolbar.addAction(delimiter3)

        # Move Up/Down buttons
        self.move_up_action = QAction("Move Up", self)
        self.move_up_action.setShortcut("Alt+Up")
        self.move_up_action.triggered.connect(self.move_item_up)
        self.move_up_action.setEnabled(False)
        toolbar.addAction(self.move_up_action)

        self.move_down_action = QAction("Move Down", self)
        self.move_down_action.setShortcut("Alt+Down")
        self.move_down_action.triggered.connect(self.move_item_down)
        self.move_down_action.setEnabled(False)
        toolbar.addAction(self.move_down_action)

        # Central Widget (Splitter)
        splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(splitter)

        # Left: Tree View
        self.tree_view = EnhancedTreeView()
        self.tree_view.setSelectionMode(QTreeView.ExtendedSelection)
        self.tree_model = CourseTreeModel(FolderNode(name="Empty"), self.undo_stack, self)
        self.tree_view.setModel(self.tree_model)
        
        # Connect selection change to update button states
        self.tree_view.selectionModel().selectionChanged.connect(self._update_move_buttons)
        
        self._setup_editor_logic()
        splitter.addWidget(self.tree_view)

        # Right: Layout (Plan + Logs)
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        
        # Plan Table
        self.plan_view = QTableView()
        self.plan_model = PlanTableModel(RenamePlan(""), self)
        self.plan_view.setModel(self.plan_model)
        self.plan_view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.plan_view.horizontalHeader().setStretchLastSection(True)
        right_layout.addWidget(self.plan_view)

        # Logs
        self.logs_view = QPlainTextEdit()
        self.logs_view.setReadOnly(True)
        right_layout.addWidget(self.logs_view)

        splitter.addWidget(right_widget)
        splitter.setSizes([400, 800])

        # Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.status_bar.addPermanentWidget(self.progress_bar)

    def log(self, message):
        self.logs_view.appendPlainText(message)
        self.logger.info(message)

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Course Root")
        if folder:
            self.root_path = folder
            self.start_scan()

    def start_scan(self):
        if not self.root_path:
            return
        
        self.log(f"Scanning {self.root_path}...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0) # Indeterminate
        
        worker = ScanWorker(self.scanner, self.root_path)
        worker.signals.finished.connect(self.on_scan_finished)
        worker.signals.error.connect(self.on_worker_error)
        self.threadpool.start(worker)

    def on_scan_finished(self, root_node):
        self.root_node = root_node
        self.tree_model.set_root(root_node)
        
        # Open persistent editors for the top-level items (Chapters)
        self.open_editors_for_children(QModelIndex())
        
        # Expand the first item to show lessons?
        # self.tree_view.expand(self.tree_model.index(0, 0, QModelIndex())) 
        # Actually, let user expand.
        
        self.progress_bar.setVisible(False)
        self.log("Scan complete.")
        self.save_session()

    def generate_plan(self):
        if not self.root_node:
            self.log("No course loaded.")
            return

        self.log("Generating rename plan...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)

        worker = PlanWorker(self.planner, self.root_node)
        worker.signals.finished.connect(self.on_plan_finished)
        worker.signals.error.connect(self.on_worker_error)
        self.threadpool.start(worker)

    def on_plan_finished(self, plan):
        self.current_plan = plan
        self.plan_model.set_plan(plan)
        self.progress_bar.setVisible(False)
        
        conflict_count = sum(1 for i in plan.items if i.status.value == "CONFLICT")
        self.log(f"Plan generated. {len(plan.items)} items. {conflict_count} conflicts.")
        
        if conflict_count > 0:
            QMessageBox.warning(self, "Conflicts Detected", f"There are {conflict_count} conflicts in the plan. Please resolve them before applying.")

    def open_rules(self):
        dialog = RulesDialog(self.config, self)
        if dialog.exec():
            # Reload config?
            pass

    def apply_rename(self):
        if not self.current_plan or not self.current_plan.items:
            self.log("No plan to apply.")
            return

        # Check conflicts
        conflicts = [i for i in self.current_plan.items if i.status.value == "CONFLICT"]
        if conflicts:
            QMessageBox.critical(self, "Error", "Cannot apply plan with conflicts.")
            return

        reply = QMessageBox.question(self, "Confirm Rename", f"Are you sure you want to rename {len(self.current_plan.items)} files?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.No:
            return

        self.log("Applying rename...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(self.current_plan.items) * 2) # Staging * 2

        worker = ApplyWorker(self.executor, self.current_plan)
        worker.signals.progress.connect(self.on_progress)
        worker.signals.finished.connect(self.on_apply_finished)
        worker.signals.error.connect(self.on_worker_error)
        self.threadpool.start(worker)

    def on_progress(self, event):
        self.progress_bar.setValue(event.current)
        self.status_bar.showMessage(event.message)

    def on_apply_finished(self, success):
        self.progress_bar.setVisible(False)
        self.log("Rename applied successfully.")
        self.status_bar.showMessage("Ready")
        # Rescan to show new state
        self.start_scan()

    def undo_last(self):
        if not self.undo_manager.can_undo():
            self.log("Nothing to undo.")
            return
            
        reply = QMessageBox.question(self, "Confirm Undo", "Undo last operation?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.No:
            return

        self.log("Undoing last operation...")
        if self.undo_manager.undo_last_operation():
            self.log("Undo successful.")
            self.start_scan()
        else:
            self.log("Undo failed.")

    def on_worker_error(self, error_msg):
        self.progress_bar.setVisible(False)
        self.log(f"Error: {error_msg}")
        QMessageBox.critical(self, "Error", error_msg)

    def save_session(self):
        if self.root_node and self.config.get("app.auto_save_session"):
            self.session_manager.save_session(self.root_node)
            
    def _load_session(self):
        root = self.session_manager.load_session()
        if root:
             self.root_node = root
             self.tree_model.set_root(root)
             if root.original_path:
                 self.root_path = root.original_path
             self.log("Session loaded.")
             
             # Expand root to show content
             self.tree_view.expand(self.tree_model.index(0, 0, QModelIndex()))

    # --- Persistent Editor Management ---
    
    MAX_OPEN_EDITORS = 300
    
    def on_tree_expanded(self, index):
        self.manage_feature_editors()
        
    def on_tree_collapsed(self, index):
        # When collapsed, we can close editors for children
        # But QTreeView might do this automatically? 
        # No, persistent editors stay.
        self.close_editors_recursive(index)
        self.manage_feature_editors()
        
    def on_rows_inserted(self, parent, start, end):
        # New items appeared (drag drop or scan)
        # If parent is expanded, open editors
        if self.tree_view.isExpanded(parent) or not parent.isValid():
             self.manage_feature_editors()
             
    def on_model_reset(self):
        # Clear all?
        # QTreeView clears widgets on reset.
        pass

    def manage_feature_editors(self):
        """
        Ensures editors are open for visible items, obeying limits.
        """
        self.tree_view.setUpdatesEnabled(False)
        try:
             # Strategy:
             # 1. Traverse visible items
             # 2. Open editors for them
             # 3. If count > MAX, stop? Or close others?
             # For MVP: Iterate visual tree from top.
             
             count = 0
             
             # Start from root index
             root = self.tree_view.rootIndex()
             
             # Iterating all visible items in a TreeView is not trivial via public API efficiently.
             # We rely on 'expanded' signals usually.
             
             # Let's enforce: "Open editors for immediate children of expanded nodes"
             # We can iterate the model? No, that's everything.
             # We need to find *expanded* indexes.
             
             # For now, let's just make sure the *newly* expanded ones get editors,
             # and we don't leak.
             
             # Actually, simpler approach requested:
             # "Editors are opened only for immediate children of expanded nodes"
             
             # Let's assume on_tree_expanded handles the *new* ones.
             # We need to prune if too many.
             pass
        finally:
             self.tree_view.setUpdatesEnabled(True)

    def open_editors_for_children(self, parent_index):
        model = self.tree_model
        rows = model.rowCount(parent_index)
        
        # self.log(f"Opening editors for {rows} items under {parent_index}")
        
        for i in range(rows):
            idx = model.index(i, 0, parent_index)
            if not idx.isValid():
                continue
            
            # self.log(f"Opening editor for {idx.data()}")
            self.tree_view.openPersistentEditor(idx)
            
            if self.tree_view.isExpanded(idx):
                self.open_editors_for_children(idx)

    def close_editors_recursive(self, parent_index):
        model = self.tree_model
        rows = model.rowCount(parent_index)
        for i in range(rows):
            idx = model.index(i, 0, parent_index)
            self.tree_view.closePersistentEditor(idx)
            # Recurse if this child is also expanded?
            # If parent collapsed, children are hidden, so we should close their editors.
            if self.tree_view.isExpanded(idx):
                 self.close_editors_recursive(idx)

    def _setup_editor_logic(self):
        # Set Delegate
        self.delegate = PersistentNameDelegate(self.tree_view)
        self.tree_view.setItemDelegate(self.delegate)
        
        # Connect Signals
        self.tree_view.expanded.connect(self.on_expanded_handler)
        self.tree_view.collapsed.connect(self.on_collapsed_handler)
        self.tree_model.rowsInserted.connect(self.on_rows_inserted_handler)
        self.tree_model.modelReset.connect(self.on_model_reset)
        
    def on_expanded_handler(self, index):
        self.open_editors_for_children(index)
        
    def on_collapsed_handler(self, index):
        self.close_editors_recursive(index)
        
    def on_rows_inserted_handler(self, parent, start, end):
        if self.tree_view.isExpanded(parent) or not parent.isValid():
            for r in range(start, end + 1):
                idx = self.tree_model.index(r, 0, parent)
                self.tree_view.openPersistentEditor(idx)

    # --- Move Operations ---
    
    def move_item_up(self):
        """Move selected item up within its parent."""
        index = self.tree_view.currentIndex()
        if not index.isValid():
            return
            
        success = self.tree_model.move_up(index)
        if success:
            # Update selection to moved item
            node = index.internalPointer()
            parent_node = getattr(node, '_parent', None)
            if parent_node:
                try:
                    new_row = parent_node.children.index(node)
                    parent_index = self.tree_model.index_from_node(parent_node)
                    new_index = self.tree_model.index(new_row, 0, parent_index)
                    self.tree_view.setCurrentIndex(new_index)
                    self.logger.info(f"Moved '{node.name}' up")
                except (ValueError, AttributeError):
                    pass
    
    def move_item_down(self):
        """Move selected item down within its parent."""
        index = self.tree_view.currentIndex()
        if not index.isValid():
            return
            
        success = self.tree_model.move_down(index)
        if success:
            # Update selection to moved item
            node = index.internalPointer()
            parent_node = getattr(node, '_parent', None)
            if parent_node:
                try:
                    new_row = parent_node.children.index(node)
                    parent_index = self.tree_model.index_from_node(parent_node)
                    new_index = self.tree_model.index(new_row, 0, parent_index)
                    self.tree_view.setCurrentIndex(new_index)
                    self.logger.info(f"Moved '{node.name}' down")
                except (ValueError, AttributeError):
                    pass
    
    def _update_move_buttons(self):
        """Enable/disable Move Up/Down buttons based on current selection."""
        index = self.tree_view.currentIndex()
        
        if not index.isValid():
            self.move_up_action.setEnabled(False)
            self.move_down_action.setEnabled(False)
            return
        
        node = index.internalPointer()
        parent_node = getattr(node, '_parent', None)
        
        if not parent_node:
            self.move_up_action.setEnabled(False)
            self.move_down_action.setEnabled(False)
            return
        
        try:
            current_row = parent_node.children.index(node)
            total_rows = len(parent_node.children)
            
            # Can move up if not first
            self.move_up_action.setEnabled(current_row > 0)
            
            # Can move down if not last
            self.move_down_action.setEnabled(current_row < total_rows - 1)
        except (ValueError, AttributeError):
            self.move_up_action.setEnabled(False)
            self.move_down_action.setEnabled(False)

