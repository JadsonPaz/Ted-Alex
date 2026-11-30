"""Movimentações financeiras (RF08). Movimentacao é abstrata; cada tipo define seu efeito no caixa (RN07)."""
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal

from ..exceptions import ValidacaoError
from ._util import formatar_data, formatar_dinheiro, para_data, para_dinheiro, texto_obrigatorio, texto_opcional
from .enums import TipoMovimentacao


class Movimentacao(ABC):
    tipo: TipoMovimentacao

    def __init__(self, valor, descricao, data=None, forma_pagamento="", pedido=None, *, id=None):
        self._id = id
        self.valor = valor
        self.descricao = descricao
        self.data = data or date.today()
        self.forma_pagamento = forma_pagamento
        self._pedido = pedido  # associação opcional (0..1) com o pedido

    @property
    def id(self):
        return self._id

    def atribuir_id(self, valor):
        if self._id is not None:
            raise ValidacaoError("A movimentação já possui identificador.")
        self._id = valor

    @property
    def valor(self):
        return self._valor

    @valor.setter
    def valor(self, valor):
        dinheiro = para_dinheiro(valor, "valor")
        if dinheiro <= 0:
            raise ValidacaoError("O valor da movimentação deve ser positivo.")
        self._valor = dinheiro

    @property
    def descricao(self):
        return self._descricao

    @descricao.setter
    def descricao(self, valor):
        self._descricao = texto_obrigatorio(valor, "descrição", 200)

    @property
    def data(self):
        return self._data

    @data.setter
    def data(self, valor):
        self._data = para_data(valor)

    @property
    def forma_pagamento(self):
        return self._forma_pagamento

    @forma_pagamento.setter
    def forma_pagamento(self, valor):
        self._forma_pagamento = texto_opcional(valor)

    @property
    def pedido(self):
        return self._pedido

    @abstractmethod
    def efeito_no_caixa(self):
        """Valor com sinal: positivo entra no caixa, negativo sai."""

    @staticmethod
    def criar(tipo, valor, descricao, data=None, forma_pagamento="", pedido=None):
        """Fábrica: devolve Recebimento, Gasto ou Devolucao conforme o tipo."""
        classe = {TipoMovimentacao.RECEBIMENTO: Recebimento, TipoMovimentacao.GASTO: Gasto,
                  TipoMovimentacao.DEVOLUCAO: Devolucao}[TipoMovimentacao.de_texto(tipo)]
        return classe(valor, descricao, data, forma_pagamento, pedido)

    def __str__(self):
        return f"{formatar_data(self._data)} - {self.tipo.value} - {self._descricao} - {formatar_dinheiro(self._valor)}"

    def __repr__(self):
        return f"{type(self).__name__}(id={self._id!r}, valor={str(self._valor)!r}, descricao={self._descricao!r})"

    def __eq__(self, outro):
        if not isinstance(outro, Movimentacao):
            return NotImplemented
        if self is outro:
            return True
        return self._id is not None and self._id == outro._id

    def __hash__(self):
        return hash(self._id) if self._id is not None else id(self)


class Recebimento(Movimentacao):
    tipo = TipoMovimentacao.RECEBIMENTO

    def efeito_no_caixa(self):
        return self._valor


class Gasto(Movimentacao):
    tipo = TipoMovimentacao.GASTO

    def efeito_no_caixa(self):
        return -self._valor


class Devolucao(Movimentacao):
    """Devolução é um lançamento novo: nunca apaga o recebimento original (RN12)."""
    tipo = TipoMovimentacao.DEVOLUCAO

    def efeito_no_caixa(self):
        return -self._valor
