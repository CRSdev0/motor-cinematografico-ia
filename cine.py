"""Entrada de línea de comandos para el motor."""
import sys
import site
from pathlib import Path
site.addsitedir(str(Path(__file__).resolve().parent/".deps"))
from motor.cli import main

if __name__ == "__main__":
    sys.exit(main())
