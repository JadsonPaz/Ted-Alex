"""Cliente do serviço de afiação."""
from datetime import date

from ..exceptions import ValidacaoError
from ._util import apenas_digitos, texto_obrigatorio, texto_opcional
from .enums import StatusItem


class Cliente:
    def __init__(self, nome, telefone, observacoes="", *, id=None, cadastrado_em=None):
        self._id = id
        self.nome = nome
        self.telefone = telefone
        self.observacoes = observacoes
        self._cadastrado_em = cadastrado_em or date.today()
        self._pedidos = []  # agregação: o cliente reúne seus pedidos

    @property
    def id(self):
        return self._id

    def atribuir_id(self, valor):
        if self._id is not None:
            raise ValidacaoError("O cliente já possui identificador.")
        self._id = valor

    @property
    def nome(self):
        return self._nome

    @nome.setter
    def nome(self, valor):
        self._nome = texto_obrigatorio(valor, "nome", 120)

    @property
    def telefone(self):
        return self._telefone

    @telefone.setter
    def telefone(self, valor):
        digitos = apenas_digitos(valor)
        if digitos.startswith("55") and len(digitos) in (12, 13):
            digitos = digitos[2:]
        if len(digitos) not in (10, 11):
            raise ValidacaoError("Telefone inválido: informe o DDD e o número.")
        if len(digitos) == 11 and digitos[2] != "9":
            raise ValidacaoError("Telefone celular inválido: o número deve começar com 9 depois do DDD.")
        if len(digitos) == 11:
            self._telefone = f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"
        else:
            self._telefone = f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"

    @property
    def telefone_numeros(self):
        return apenas_digitos(self._telefone)

    @property
    def observacoes(self):
        return self._observacoes

    @observacoes.setter
    def observacoes(self, valor):
        self._observacoes = texto_opcional(valor)

    @property
    def cadastrado_em(self):
        return self._cadastrado_em

    # ----- relacionamento com pedidos -----
    @property
    def pedidos(self):
        return tuple(self._pedidos)

    def _registrar_pedido(self, pedido):
        if pedido not in self._pedidos:
            self._pedidos.append(pedido)

    def pedidos_ativos(self):
        return [p for p in self._pedidos if not p.status.final]

    def pedidos_entregues(self):
        return [p for p in self._pedidos if p.status is StatusItem.ENTREGUE]

    def pedidos_cancelados(self):
        return [p for p in self._pedidos if p.status is StatusItem.CANCELADO]

    def possui_pedidos(self):
        return bool(self._pedidos)

    # ----- métodos especiais -----
    def __str__(self):
        return f"{self._nome} - {self._telefone}"

    def __repr__(self):
        return f"Cliente(id={self._id!r}, nome={self._nome!r}, telefone={self._telefone!r})"

    def __eq__(self, outro):
        if not isinstance(outro, Cliente):
            return NotImplemented
        if self is outro:
            return True
        return self._id is not None and self._id == outro._id

    def __hash__(self):
        return hash(self._id) if self._id is not None else id(self)
