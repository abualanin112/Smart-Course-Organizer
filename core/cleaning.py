import re
import os
from typing import List
from infra.config import ConfigManager

class NameCleaner:
    def __init__(self, config: ConfigManager):
        self.config = config

    def clean(self, name: str) -> str:
        name_config = self.config.get("cleaning")
        
        # Remove junk patterns
        for pattern in name_config.get("junk_patterns", []):
            try:
                name = re.sub(pattern, "", name)
            except re.error:
                pass # Log error but continue

        # Replace spaces
        if name_config.get("replace_spaces", True):
            replacement = name_config.get("space_replacement", "_")
            name = name.replace(" ", replacement)

        # Remove duplicate separators
        if name_config.get("remove_duplicate_separators", True):
            sep = name_config.get("space_replacement", "_")
            # Replace multiple occurrences of separator with single
            if sep:
                name = re.sub(f"{re.escape(sep)}+", sep, name)
                
        # Trim whitespace (and separators from edges)
        if name_config.get("trim_whitespace", True):
            name = name.strip()
            sep = name_config.get("space_replacement", "_")
            if sep:
                name = name.strip(sep)

        return name

    def format_template(self, template: str, context: dict) -> str:
        try:
            return template.format(**context)
        except KeyError:
            return context.get("title", "Unknown") # Fallback
