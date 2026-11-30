"""Item (alicate, tesoura ou outro objeto) de um pedido."""
from ..exceptions import TransicaoInvalidaError, ValidacaoError
from ._util import formatar_dinheiro, para_dinheiro, texto_obrigatorio, texto_opcional
from .enums import StatusItem


class Item:
    def __init__(self, tipo, descricao, valor=0, *, status=StatusItem.RECEBIDO, observacao_estado="", id=None):
        self._id = id
        self.tipo = tipo
        self.descricao = descricao
        self.valor = valor
        self._status = StatusItem.de_texto(status)  # RN04: todo item tem status
        self.observacao_estado = observacao_estado

    @property
    def id(self):
        return self._id

    def atribuir_id(self, valor):
        if self._id is not None:
            raise ValidacaoError("O item já possui identificador.")
        self._id = valor

    @property
    def tipo(self):
        return self._tipo

    @tipo.setter
    def tipo(self, valor):
        self._tipo = texto_obrigatorio(valor, "tipo do item", 60)

    @property
    def descricao(self):
        return self._descricao

    @descricao.setter
    def descricao(self, valor):
        # RN03: cada item precisa de descrição própria
        self._descricao = texto_obrigatorio(valor, "descrição do item", 200)

    @property
    def valor(self):
        return self._valor

    @valor.setter
    def valor(self, valor):
        dinheiro = para_dinheiro(valor, "valor do item")
        if dinheiro < 0:
            raise ValidacaoError("O valor do item não pode ser negativo.")
        self._valor = dinheiro

    @property
    def observacao_estado(self):
        return self._observacao_estado

    @observacao_estado.setter
    def observacao_estado(self, valor):
        self._observacao_estado = texto_opcional(valor)

    @property
    def status(self):
        return self._status

    def mudar_status(self, novo):
        """Muda o status seguindo o fluxo permitido (RN05)."""
        novo = StatusItem.de_texto(novo)
        if not self._status.pode_ir_para(novo):
            raise TransicaoInvalidaError(
                f"O item '{self._descricao}' não pode ir de '{self._status.value}' para '{novo.value}'."
            )
        self._status = novo

    def __str__(self):
        return f"{self._tipo} - {self._descricao} ({formatar_dinheiro(self._valor)}) [{self._status.value}]"

    def __repr__(self):
        return f"Item(id={self._id!r}, tipo={self._tipo!r}, descricao={self._descricao!r}, status={self._status.name})"
