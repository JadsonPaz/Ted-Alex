"""Leitura e gravação do arquivo JSON onde os dados ficam guardados."""
import json
import os
from pathlib import Path

from ..exceptions import PersistenciaError

VERSAO = 1


class ArmazenamentoJSON:
    def __init__(self, caminho):
        self._caminho = Path(caminho)

    @property
    def caminho(self):
        return self._caminho

    def existe(self):
        return self._caminho.exists()

    def carregar(self):
        """Devolve o conteúdo do arquivo ou um dicionário vazio se ele ainda não existir."""
        if not self._caminho.exists():
            return {}
        try:
            with open(self._caminho, encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
        except json.JSONDecodeError as erro:
            raise PersistenciaError(f"O arquivo {self._caminho} está corrompido: {erro}") from erro
        except OSError as erro:
            raise PersistenciaError(f"Não foi possível ler {self._caminho}: {erro}") from erro
        if not isinstance(dados, dict):
            raise PersistenciaError(f"O arquivo {self._caminho} não tem o formato esperado.")
        return dados

    def salvar(self, dados):
        """Grava em um arquivo temporário e depois troca, para não perder dados se algo falhar."""
        try:
            self._caminho.parent.mkdir(parents=True, exist_ok=True)
            temporario = self._caminho.with_suffix(self._caminho.suffix + ".tmp")
            with open(temporario, "w", encoding="utf-8") as arquivo:
                json.dump({"versao": VERSAO, **dados}, arquivo, ensure_ascii=False, indent=2)
            os.replace(temporario, self._caminho)
        except OSError as erro:
            raise PersistenciaError(f"Não foi possível gravar {self._caminho}: {erro}") from erro
