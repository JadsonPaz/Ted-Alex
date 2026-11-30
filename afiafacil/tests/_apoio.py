"""Funções de apoio compartilhadas pelos testes."""
from datetime import datetime

from afiafacil.models import Cliente, Item, Pedido, Usuario
from afiafacil.services import Sistema

Usuario.ITERACOES = 1000  # deixa o PBKDF2 rápido nos testes


class RelogioFalso:
    """Relógio controlado para os testes."""

    def __init__(self, agora=datetime(2026, 11, 20, 10, 0)):
        self.agora = agora

    def __call__(self):
        return self.agora


def criar_cliente(nome="Maria Souza", telefone="(11) 98765-4321"):
    return Cliente(nome, telefone)


def criar_pedido(cliente=None, itens=None, **kwargs):
    cliente = cliente or criar_cliente()
    itens = itens or [Item("Alicate de Cutícula", "Mundial 777", 15), Item("Tesoura", "Ponta curva", "20,00")]
    return Pedido(cliente, itens, **kwargs)


def criar_sistema(caminho=None):
    """Sistema com um administrador (admin) e um colaborador (colab) já cadastrados."""
    relogio = RelogioFalso()
    sistema = Sistema(caminho, relogio)
    admin = sistema.banco.usuarios.adicionar(Usuario.criar("Administrador", "Dona Ana", "admin", "admin123"))
    colab = sistema.banco.usuarios.adicionar(Usuario.criar("Colaborador", "Joao Lima", "joao", "senha123"))
    return sistema, admin, colab, relogio
