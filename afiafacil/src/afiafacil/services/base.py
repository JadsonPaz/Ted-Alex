"""Base dos serviços: controle de permissão com registro das tentativas negadas (RF10)."""
from datetime import datetime

from ..exceptions import PermissaoNegadaError


class ServicoBase:
    def __init__(self, banco, relogio=None):
        self._banco = banco
        self._relogio = relogio or datetime.now

    def _autorizar(self, usuario, acao):
        if usuario is None:
            raise PermissaoNegadaError("É preciso estar autenticado para usar o sistema (RN08).")
        if not usuario.pode(acao):
            if usuario.ativo:
                self._banco.registrar_tentativa_negada(usuario.login, acao.value, self._relogio())
            usuario.exigir(acao)
