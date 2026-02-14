from dataclasses import dataclass
from typing import Any, Optional

@dataclass
class AppEvent:
    name: str
    data: Any = None

@dataclass
class ProgressEvent:
    operation: str
    current: int
    total: int
    message: str = ""
    can_cancel: bool = False

@dataclass
class LogEvent:
    level: str  # INFO, WARNING, ERROR
    message: str
    context: Optional[str] = None

@dataclass
class ScanCompleteEvent:
    root_node: Any # FolderNode

@dataclass
class PlanGeneratedEvent:
    plan: Any # RenamePlan

@dataclass
class OperationCompleteEvent:
    success: bool
    message: str
