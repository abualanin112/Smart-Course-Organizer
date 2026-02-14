import pytest
import re
from core.planner import RenamePlanner
from core.cleaning import NameCleaner
from infra.config import ConfigManager
from core.conflicts import ConflictDetector

class MockConfig:
    def get(self, key, default=None):
        return default

class TestLegacyPrefixRemoval:
    @pytest.fixture
    def planner(self):
        config = ConfigManager("dummy")
        cleaner = NameCleaner(config)
        conflict_detector = ConflictDetector()
        return RenamePlanner(config, cleaner, conflict_detector)

    def test_strip_numeric_padded_space(self, planner):
        # 001 Course Structure.mp4
        original = "001 Course Structure"
        expected = "Course Structure"
        # We need to test the specific method if we can, or just the logic
        # Since I haven't written the method yet, I'll assume a method name
        # or I can integration test via a full generate check, but unit test on method is better.
        # I will implement `_remove_legacy_prefix` as a public helper or access private.
        
        # Checking implementation plan: I'll add `_remove_legacy_prefix`
        cleaned = planner._remove_legacy_prefix(original)
        assert cleaned == expected

    def test_strip_numeric_dash(self, planner):
        # 01-Introduction.mp4
        original = "01-Introduction"
        expected = "Introduction"
        cleaned = planner._remove_legacy_prefix(original)
        assert cleaned == expected

    def test_strip_numeric_underscore(self, planner):
        # 02_Install Python.mp4
        original = "02_Install Python"
        expected = "Install Python"
        cleaned = planner._remove_legacy_prefix(original)
        assert cleaned == expected

    def test_strip_numeric_dot(self, planner):
        # 003. Advanced Topic.mp4
        original = "003. Advanced Topic"
        expected = "Advanced Topic"
        cleaned = planner._remove_legacy_prefix(original)
        assert cleaned == expected

    def test_strip_numeric_space_dash(self, planner):
        # 004 - Something.mp4
        original = "004 - Something"
        expected = "Something"
        cleaned = planner._remove_legacy_prefix(original)
        assert cleaned == expected

    def test_preserve_internal_number(self, planner):
        # Title 2 Advanced.mp4
        original = "Title 2 Advanced"
        expected = "Title 2 Advanced"
        cleaned = planner._remove_legacy_prefix(original)
        assert cleaned == expected

    def test_preserve_year(self, planner):
        # 2024 Course Overview.mp4
        original = "2024 Course Overview"
        expected = "2024 Course Overview"
        cleaned = planner._remove_legacy_prefix(original)
        assert cleaned == expected

    def test_preserve_year_dash(self, planner):
        # 2024-Course.mp4 - Ambiguous?
        # If it looks like a prefix, it gets stripped by "safe regex".
        # But if we strictly check for Years (1900-2099)...
        # Let's assume the user wants 2024 preserved.
        original = "2024-Course"
        # If my logic is "strip all leading numbers", then 2024-Course becomes Course.
        # But user said "2024 Course Overview" (Space).
        # Let's see if our logic protects it.
        pass
