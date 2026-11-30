"""Banco: reúne os repositórios e controla a gravação do arquivo JSON."""
from datetime import datetime

from ..exceptions import AfiaFacilError, PersistenciaError
from ..models import TentativaNegada
from ..models._util import para_data_hora
from .armazenamento import ArmazenamentoJSON
from .repositorios import (ClienteRepositorio, MovimentacaoRepositorio, PedidoRepositorio,
                           UsuarioRepositorio)


class Banco:
    """Se `caminho` for None os dados ficam só em memória (útil em testes e demonstrações)."""

    def __init__(self, caminho=None):
        self._armazenamento = ArmazenamentoJSON(caminho) if caminho else None
        self._carregando = True
        self.usuarios = UsuarioRepositorio(self)
        self.clientes = ClienteRepositorio(self)
        self.pedidos = PedidoRepositorio(self)
        self.movimentacoes = MovimentacaoRepositorio(self)
        self.tentativas_negadas = []
        self._carregar_arquivo()
        self._carregando = False

    @property
    def caminho(self):
        return self._armazenamento.caminho if self._armazenamento else None

    def _carregar_arquivo(self):
        if not self._armazenamento:
            return
        self._carregar_dados(self._armazenamento.carregar())

    def _carregar_dados(self, dados):
        # a ordem importa: pedidos dependem de clientes, movimentações dependem de pedidos
        self.usuarios._carregar(dados.get("usuarios", []))
        self.clientes._carregar(dados.get("clientes", []))
        self.pedidos._carregar(dados.get("pedidos", []))
        self.movimentacoes._carregar(dados.get("movimentacoes", []))
        try:
            self.tentativas_negadas = [
                TentativaNegada(para_data_hora(t["data"]), t["login"], t["acao"])
                for t in dados.get("tentativas_negadas", [])
            ]
        except (KeyError, TypeError, AfiaFacilError) as erro:
            raise PersistenciaError(f"Registro inválido em 'tentativas_negadas': {erro!r}") from erro

    def importar(self, dados):
        """Carrega um dicionário (mesmo formato do arquivo JSON) e grava."""
        self._carregando = True
        try:
            self._carregar_dados(dados)
        finally:
            self._carregando = False
        self.salvar()

    def para_dict(self):
        return {
            "usuarios": self.usuarios.para_lista(),
            "clientes": self.clientes.para_lista(),
            "pedidos": self.pedidos.para_lista(),
            "movimentacoes": self.movimentacoes.para_lista(),
            "tentativas_negadas": [
                {"data": t.data.isoformat(timespec="seconds"), "login": t.login, "acao": t.acao}
                for t in self.tentativas_negadas
            ],
        }

    def salvar(self):
        if self._carregando or not self._armazenamento:
            return
        self._armazenamento.salvar(self.para_dict())

    def registrar_tentativa_negada(self, login, acao, quando=None):
        tentativa = TentativaNegada(quando or datetime.now(), login, acao)
        self.tentativas_negadas.append(tentativa)
        self.salvar()
        return tentativa

    def esta_vazio(self):
        return not (len(self.usuarios) or len(self.clientes) or len(self.pedidos) or len(self.movimentacoes))
