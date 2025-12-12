"""Pytest configuration: ensure project root is on sys.path so tests can import src."""
import sys
from pathlib import Path

# Add the project root to sys.path so that 'import src' works from tests
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))
