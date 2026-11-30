"""Permite rodar `python -m unittest` na raiz do projeto sem instalar o pacote."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
