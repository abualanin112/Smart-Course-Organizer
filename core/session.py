import json
import os
from dataclasses import asdict
from typing import Optional
from core.models import FolderNode, LessonNode, NodeType, Node

class NodeEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, NodeType):
            return obj.value
        return super().default(obj)

class SessionManager:
    def __init__(self, storage_path: str = "session.json"):
        self.storage_path = storage_path

    def save_session(self, root_node: FolderNode):
        data = asdict(root_node)
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, cls=NodeEncoder)
        except Exception as e:
            print(f"Failed to save session: {e}")

    def load_session(self) -> Optional[FolderNode]:
        if not os.path.exists(self.storage_path):
            return None
        
        try:
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return self._dict_to_node(data)
        except Exception as e:
            print(f"Failed to load session: {e}")
            return None

    def _dict_to_node(self, data: dict) -> Node:
        node_type = NodeType(data.get('type', 'lesson'))
        
        if node_type == NodeType.FOLDER:
            node = FolderNode(
                id=data.get('id'),
                name=data.get('name'),
                parent_id=data.get('parent_id'),
                original_path=data.get('original_path'),
                has_children_loaded=data.get('has_children_loaded', False)
            )
            node.children = [self._dict_to_node(child) for child in data.get('children', [])]
            return node
        else:
            return LessonNode(
                id=data.get('id'),
                name=data.get('name'),
                parent_id=data.get('parent_id'),
                original_path=data.get('original_path'),
                extension=data.get('extension', '')
            )
