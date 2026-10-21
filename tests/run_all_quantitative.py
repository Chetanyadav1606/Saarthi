"""
Convenience launcher for Saarthi Quantitative Benchmarks from project root.
Usage:
    cd backend; .\\venv\\Scripts\\python.exe tests/quantitative/run_all.py
"""

import sys
import subprocess
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent / "backend"
python_exe = backend_dir / "venv" / "Scripts" / "python.exe"

if not python_exe.exists():
    python_exe = "python"

cmd = [str(python_exe), "-m", "tests.quantitative.run_all"]
print(f"Launching Quantitative Test Suite in {backend_dir}...")
sys.exit(subprocess.run(cmd, cwd=str(backend_dir)).returncode)
