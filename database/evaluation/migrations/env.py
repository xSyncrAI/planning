"""evaluation owns only its own migration history."""

from pathlib import Path
from runpy import run_path

run_path(str(Path(__file__).with_name("runtime.py")))["run"]()
