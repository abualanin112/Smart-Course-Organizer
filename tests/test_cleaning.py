import pytest
import os
from core.cleaning import NameCleaner
from infra.config import ConfigManager

# Mock config
class MockConfig(ConfigManager):
    def __init__(self, settings):
        self._config = settings
    def get(self, path, default=None):
        return super().get(path, default)

def test_cleaning_basics():
    settings = {
        "cleaning": {
            "junk_patterns": [r"\[.*?\]"],
            "replace_spaces": True,
            "space_replacement": "_",
            "trim_whitespace": True
        }
    }
    cleaner = NameCleaner(MockConfig(settings))
    
    # Test valid junk removal
    assert cleaner.clean("[1080p] My Course [Promo]") == "My_Course"
    
    # Test spaces
    assert cleaner.clean("  Hello World  ") == "Hello_World"

def test_template_formatting():
    settings = {
        "cleaning": {}
    }
    cleaner = NameCleaner(MockConfig(settings))
    
    context = {"chapter": 1, "lesson": 5, "title": "Intro"}
    template = "{chapter:02d}_{lesson:02d}_{title}"
    
    assert cleaner.format_template(template, context) == "01_05_Intro"
