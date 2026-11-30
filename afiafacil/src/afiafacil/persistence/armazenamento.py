"""Leitura e gravação do arquivo JSON onde os dados ficam guardados."""
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

from ..exceptions import PersistenciaError

VERSAO = 1


class ArmazenamentoJSON:
    def __init__(self, caminho):
        self._caminho = Path(caminho)

    @property
    def caminho(self):
        return self._caminho

    @property
    def pasta_backups(self):
        return self._caminho.parent / "backups"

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

    def criar_backup(self, destino=None):
        """Cria uma cópia de backup do arquivo de dados atual em disco de forma atômica."""
        if not self.existe():
            raise PersistenciaError("Não há arquivo de dados salvo para realizar backup.")
        if destino is None:
            pasta = self.pasta_backups
            pasta.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            destino = pasta / f"{self._caminho.stem}_{timestamp}.json.bak"
        else:
            destino = Path(destino)
            destino.parent.mkdir(parents=True, exist_ok=True)
        temporario = destino.with_suffix(destino.suffix + ".tmp")
        try:
            shutil.copy2(self._caminho, temporario)
            os.replace(temporario, destino)
            return destino
        except OSError as erro:
            try:
                temporario.unlink(missing_ok=True)
            except OSError:
                pass
            raise PersistenciaError(f"Não foi possível criar backup em {destino}: {erro}") from erro

    def ler_backup(self, origem):
        """Lê e valida a sintaxe JSON do arquivo de backup sem alterar o arquivo principal."""
        origem = Path(origem)
        if not origem.is_file():
            raise PersistenciaError(f"Arquivo de backup não encontrado: {origem}")
        try:
            with open(origem, encoding="utf-8") as f:
                dados = json.load(f)
        except json.JSONDecodeError as erro:
            raise PersistenciaError(f"Arquivo de backup corrompido: {erro}") from erro
        except OSError as erro:
            raise PersistenciaError(f"Não foi possível ler o backup {origem}: {erro}") from erro
        if not isinstance(dados, dict):
            raise PersistenciaError(f"O arquivo de backup {origem} não possui formato válido.")
        return dados

    def restaurar_backup(self, origem, validador=None):
        """Lê, valida (se informado) e só então restaura o arquivo principal de forma atômica."""
        dados = self.ler_backup(origem)
        if validador is not None:
            validador(dados)
        self.salvar(dados)
        return dados

    def listar_backups(self):
        """Lista os arquivos de backup existentes ordenados pelo mais recente."""
        pasta = self.pasta_backups
        if not pasta.exists():
            return []
        backups = [p for p in pasta.glob("*.bak") if p.is_file()]
        return sorted(backups, key=lambda p: p.stat().st_mtime, reverse=True)
