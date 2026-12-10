"""Hosted entry point. Configure private snapshot repository and read-only token in Secrets."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name('credit_dashboard.py')),init_globals={'CLOUD_MODE':True})
