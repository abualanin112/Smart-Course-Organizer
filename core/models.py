from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Union
import uuid
import os

class NodeType(Enum):
    FOLDER = "folder"
    LESSON = "lesson"

@dataclass
class Node:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    parent_id: Optional[str] = None
    type: NodeType = NodeType.LESSON
    
    # Define common attributes
    original_path: Optional[str] = None  # None for new placeholders
    
    # NEW: display_title for editable logical name
    # We can't use a default_factory easily for a field that depends on another.
    # So we set it to empty by default and populate it in __post_init__ or scanner.
    display_title: str = "" 

    @property
    def is_placeholder(self) -> bool:
        return self.original_path is None

@dataclass
class LessonNode(Node):
    type: NodeType = NodeType.LESSON
    extension: str = ".mp4"  # Default for placeholders

@dataclass
class FolderNode(Node):
    type: NodeType = NodeType.FOLDER
    children: List[Union['FolderNode', 'LessonNode']] = field(default_factory=list)
    has_children_loaded: bool = False # For lazy loading

class RenameStatus(Enum):
    PENDING = "PENDING"
    OK = "OK"
    CONFLICT = "CONFLICT"
    MISSING = "MISSING"
    skip = "SKIP"
    INVALID = "INVALID"

@dataclass
class RenameItem:
    id: str
    original_name: str
    new_name: str
    original_path: str
    new_path: str
    status: RenameStatus = RenameStatus.PENDING
    error_message: Optional[str] = None
    node_type: NodeType = NodeType.LESSON

@dataclass
class RenamePlan:
    root_path: str
    items: List[RenameItem] = field(default_factory=list)
    timestamp: float = 0.0

@dataclass
class CourseStructure:
    root_path: str
    root_node: FolderNode
    version: str = "1.0"
