from PySide6.QtCore import QThread, Signal, QObject, QRunnable, Slot
from core.events import ProgressEvent
from core.scanner import CourseScanner
from core.planner import RenamePlanner
from core.executor import RenameExecutor
from typing import Callable

class WorkerSignals(QObject):
    finished = Signal(object)
    error = Signal(str)
    progress = Signal(object) # ProgressEvent

class ScanWorker(QRunnable):
    def __init__(self, scanner: CourseScanner, root_path: str):
        super().__init__()
        self.scanner = scanner
        self.root_path = root_path
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            root_node = self.scanner.scan(self.root_path)
            self.signals.finished.emit(root_node)
        except Exception as e:
            self.signals.error.emit(str(e))

class PlanWorker(QRunnable):
    def __init__(self, planner: RenamePlanner, root_node):
        super().__init__()
        self.planner = planner
        self.root_node = root_node
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            plan = self.planner.generate_plan(self.root_node)
            self.signals.finished.emit(plan)
        except Exception as e:
            self.signals.error.emit(str(e))

class ApplyWorker(QRunnable):
    def __init__(self, executor: RenameExecutor, plan):
        super().__init__()
        self.executor = executor
        self.plan = plan
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            def progress_cb(event: ProgressEvent):
                self.signals.progress.emit(event)

            success = self.executor.execute_plan(self.plan, progress_callback=progress_cb)
            
            if success:
                self.signals.finished.emit(True)
            else:
                self.signals.error.emit("Execution failed or rolled back.")
                
        except Exception as e:
            self.signals.error.emit(str(e))
