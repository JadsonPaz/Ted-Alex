"""Ponto de entrada dos serviços: a classe Sistema monta o banco e todos os serviços."""
from ..persistence import Banco
from .autenticacao import AutenticacaoService
from .clientes import ClienteService, HistoricoCliente
from .financeiro import FinanceiroService, ResumoFinanceiro
from .pedidos import PedidoService
from .usuarios import UsuarioService


class Sistema:
    def __init__(self, caminho=None, relogio=None):
        self.banco = Banco(caminho)
        self.autenticacao = AutenticacaoService(self.banco, relogio)
        self.usuarios = UsuarioService(self.banco, relogio)
        self.clientes = ClienteService(self.banco, relogio)
        self.financeiro = FinanceiroService(self.banco, relogio)
        self.pedidos = PedidoService(self.banco, self.financeiro, relogio)


__all__ = ["AutenticacaoService", "ClienteService", "FinanceiroService", "HistoricoCliente", "PedidoService",
           "ResumoFinanceiro", "Sistema", "UsuarioService"]
