from pathlib import Path

"""
Utility module for path management in the project.

This module defines key directory paths used throughout the project.
"""

# Root directory of the project (two levels up from this file)
root_dir = Path(__file__).parent / ".." / ".."

# Directory containing all data files
data_dir = root_dir / "data"
