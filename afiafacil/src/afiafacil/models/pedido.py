"""Pedido de afiação. Os itens fazem parte do pedido (composição): nascem e morrem com ele."""
from datetime import date, datetime
from decimal import Decimal

from ..exceptions import RegraDeNegocioError, TransicaoInvalidaError, ValidacaoError
from ._util import (formatar_data_hora, formatar_dinheiro, para_data, para_data_hora, texto_obrigatorio,
                    texto_opcional)
from .cliente import Cliente
from .enums import StatusItem
from .item import Item
from .registros import Comunicacao, RegistroAlteracao

_SEM_ALTERACAO = object()


class Pedido:
    def __init__(self, cliente, itens, previsao=None, observacoes="", *, id=None, data_abertura=None,
                 observacao_previsao="", motivo_cancelamento=None, data_entrega=None,
                 entrega_confirmada_por=None, comunicacoes=None, historico=None):
        # RN01: todo pedido pertence a um cliente
        if not isinstance(cliente, Cliente):
            raise ValidacaoError("O pedido precisa estar vinculado a um cliente (RN01).")
        itens = list(itens or [])
        # RN02: pelo menos um item
        if not itens:
            raise ValidacaoError("O pedido precisa ter pelo menos um item (RN02).")

        self._id = id
        self._cliente = cliente
        self._data_abertura = para_data(data_abertura) if data_abertura else date.today()
        self._itens = []
        for item in itens:
            self._anexar_item(item)
        self._previsao = None
        self.previsao = previsao
        self.observacoes = observacoes
        self.observacao_previsao = observacao_previsao
        self._motivo_cancelamento = motivo_cancelamento
        self._data_entrega = para_data(data_entrega) if data_entrega else None
        self._entrega_confirmada_por = entrega_confirmada_por
        self._comunicacoes = list(comunicacoes or [])
        self._historico = list(historico or [])
        cliente._registrar_pedido(self)

    # ----- dados básicos -----
    @property
    def id(self):
        return self._id

    def atribuir_id(self, valor):
        if self._id is not None:
            raise ValidacaoError("O pedido já possui identificador.")
        self._id = valor

    @property
    def cliente(self):
        return self._cliente

    @property
    def data_abertura(self):
        return self._data_abertura

    @property
    def previsao(self):
        return self._previsao

    @previsao.setter
    def previsao(self, valor):
        if valor in (None, ""):
            self._previsao = None
            return
        previsao = para_data_hora(valor, "previsão")
        if previsao.date() < self._data_abertura:
            raise ValidacaoError("A previsão não pode ser anterior à data de abertura do pedido.")
        self._previsao = previsao

    @property
    def observacoes(self):
        return self._observacoes

    @observacoes.setter
    def observacoes(self, valor):
        self._observacoes = texto_opcional(valor)

    @property
    def observacao_previsao(self):
        return self._observacao_previsao

    @observacao_previsao.setter
    def observacao_previsao(self, valor):
        self._observacao_previsao = texto_opcional(valor)

    @property
    def motivo_cancelamento(self):
        return self._motivo_cancelamento

    @property
    def data_entrega(self):
        return self._data_entrega

    @property
    def entrega_confirmada_por(self):
        return self._entrega_confirmada_por

    @property
    def comunicacoes(self):
        return tuple(self._comunicacoes)

    @property
    def historico(self):
        return tuple(self._historico)

    @property
    def comunicado(self):
        return bool(self._comunicacoes)

    # ----- itens (composição) -----
    @property
    def itens(self):
        return tuple(self._itens)

    def _anexar_item(self, item):
        if not isinstance(item, Item):
            raise ValidacaoError("Só é possível adicionar objetos do tipo Item ao pedido.")
        if item.id is None:
            item.atribuir_id(max((i.id for i in self._itens), default=0) + 1)
        elif any(i.id == item.id for i in self._itens):
            raise ValidacaoError(f"Já existe um item com o código {item.id} neste pedido.")
        self._itens.append(item)

    def obter_item(self, item_id):
        for item in self._itens:
            if item.id == item_id:
                return item
        raise ValidacaoError(f"O pedido #{self._id} não possui o item {item_id}.")

    def adicionar_item(self, item, autor=None, quando=None):
        self._exigir_editavel()
        self._anexar_item(item)
        self._registrar(autor, quando, f"item {item.id} adicionado: {item.descricao}")
        return item

    def remover_item(self, item_id, autor=None, quando=None):
        self._exigir_editavel()
        item = self.obter_item(item_id)
        if len(self._itens) == 1:
            raise RegraDeNegocioError("O último item do pedido não pode ser removido (RN02).")
        self._itens.remove(item)
        self._registrar(autor, quando, f"item {item.id} removido: {item.descricao}")
        return item

    @property
    def valor_total(self):
        """Soma de todos os itens, como o pedido foi registrado."""
        return sum((i.valor for i in self._itens), start=_zero())

    @property
    def valor_a_cobrar(self):
        """Soma dos itens que não foram cancelados."""
        return sum((i.valor for i in self._itens if i.status is not StatusItem.CANCELADO), start=_zero())

    # ----- status -----
    @property
    def status(self):
        """Status geral, calculado a partir dos itens."""
        todos = [i.status for i in self._itens]
        if all(s is StatusItem.CANCELADO for s in todos):
            return StatusItem.CANCELADO
        ativos = [s for s in todos if s is not StatusItem.CANCELADO]
        if all(s is StatusItem.ENTREGUE for s in ativos):
            return StatusItem.ENTREGUE
        if all(s in (StatusItem.PRONTO, StatusItem.ENTREGUE) for s in ativos):
            return StatusItem.PRONTO
        if any(s is not StatusItem.RECEBIDO for s in ativos):
            return StatusItem.EM_AFIACAO
        return StatusItem.RECEBIDO

    def mudar_status_item(self, item_id, novo):
        novo = StatusItem.de_texto(novo)
        if novo is StatusItem.ENTREGUE:
            raise RegraDeNegocioError("A entrega só pode ser registrada com confirmação (RN10).")
        self.obter_item(item_id).mudar_status(novo)

    def avancar(self, novo):
        """Leva para `novo` todos os itens que estão na etapa imediatamente anterior."""
        novo = StatusItem.de_texto(novo)
        if novo is StatusItem.CANCELADO:
            raise TransicaoInvalidaError("Para cancelar use o método cancelar().")
        if novo is StatusItem.ENTREGUE:
            raise RegraDeNegocioError("A entrega só pode ser registrada com confirmação (RN10).")
        anterior = novo.anterior
        if anterior is None:
            raise TransicaoInvalidaError(f"Nenhum item pode voltar para '{novo.value}'.")
        alterados = [i for i in self._itens if i.status is anterior]
        if not alterados:
            raise TransicaoInvalidaError(f"Nenhum item do pedido está em '{anterior.value}'.")
        for item in alterados:
            item.mudar_status(novo)
        return alterados

    def confirmar_entrega(self, confirmado_por, data=None):
        """RN10: a entrega exige confirmação do cliente ou informação do entregador."""
        confirmado_por = texto_obrigatorio(confirmado_por, "confirmação da entrega", 80)
        if self.status is not StatusItem.PRONTO:
            raise TransicaoInvalidaError("Só é possível entregar um pedido que esteja pronto.")
        for item in self._itens:
            if item.status is StatusItem.PRONTO:
                item.mudar_status(StatusItem.ENTREGUE)
        self._data_entrega = para_data(data) if data else date.today()
        self._entrega_confirmada_por = confirmado_por

    def cancelar(self, motivo=""):
        """RF12: o pedido é cancelado, mas continua no histórico (RN12)."""
        if self.status is StatusItem.CANCELADO:
            raise RegraDeNegocioError("O pedido já está cancelado.")
        if any(i.status is StatusItem.ENTREGUE for i in self._itens):
            raise RegraDeNegocioError("Um pedido com item já entregue não pode ser cancelado.")
        for item in self._itens:
            if item.status is not StatusItem.CANCELADO:
                item.mudar_status(StatusItem.CANCELADO)
        self._motivo_cancelamento = texto_opcional(motivo) or "não informado"

    # ----- comunicação -----
    def registrar_comunicacao(self, comunicacao):
        """RN06: o serviço pronto deve ser comunicado ao cliente."""
        if not isinstance(comunicacao, Comunicacao):
            raise ValidacaoError("Informe uma comunicação válida.")
        if self.status is not StatusItem.PRONTO:
            raise RegraDeNegocioError("A comunicação de conclusão só pode ser registrada com o pedido pronto.")
        self._comunicacoes.append(comunicacao)

    # ----- edição -----
    @property
    def editavel(self):
        return not self.status.final

    def _exigir_editavel(self):
        if not self.editavel:
            raise RegraDeNegocioError(
                f"O pedido #{self._id} está {self.status.value.lower()} e não pode ser editado."
            )

    def _registrar(self, autor, quando, resumo):
        if autor:
            self._historico.append(RegistroAlteracao(quando or datetime.now(), autor, resumo))

    def editar(self, autor, *, previsao=_SEM_ALTERACAO, observacoes=_SEM_ALTERACAO,
               observacao_previsao=_SEM_ALTERACAO, itens=None, quando=None):
        """RF11 e RN11: corrige dados do pedido, guardando quem alterou, quando e o quê.

        `itens` é um dicionário {codigo_do_item: {"tipo": ..., "descricao": ..., "valor": ...}}.
        """
        self._exigir_editavel()
        autor = texto_obrigatorio(autor, "autor da alteração", 80)
        mudancas = []

        if previsao is not _SEM_ALTERACAO:
            antiga = self._previsao
            self.previsao = previsao
            if antiga != self._previsao:
                mudancas.append(f"previsão: {_fmt_previsao(antiga)} -> {_fmt_previsao(self._previsao)}")
        if observacoes is not _SEM_ALTERACAO:
            antigas = self._observacoes
            self.observacoes = observacoes
            if antigas != self._observacoes:
                mudancas.append("observações alteradas")
        if observacao_previsao is not _SEM_ALTERACAO:
            antiga_obs = self._observacao_previsao
            self.observacao_previsao = observacao_previsao
            if antiga_obs != self._observacao_previsao:
                mudancas.append("observação da previsão alterada")
        for item_id, campos in (itens or {}).items():
            item = self.obter_item(item_id)
            for campo, valor in campos.items():
                if campo not in ("tipo", "descricao", "valor", "observacao_estado"):
                    raise ValidacaoError(f"Campo de item não editável: '{campo}'.")
                antigo = getattr(item, campo)
                setattr(item, campo, valor)
                novo = getattr(item, campo)
                if antigo != novo:
                    mudancas.append(f"item {item.id}, {campo}: {_fmt(antigo)} -> {_fmt(novo)}")

        if not mudancas:
            raise ValidacaoError("Nenhuma alteração foi informada.")
        self._historico.append(RegistroAlteracao(quando or datetime.now(), autor, "; ".join(mudancas)))
        return mudancas

    # ----- métodos especiais -----
    def __len__(self):
        """Quantidade de itens do pedido."""
        return len(self._itens)

    def __iter__(self):
        return iter(self._itens)

    def __str__(self):
        return (f"Pedido #{self._id} - {self._cliente.nome} - {self.status.value} - "
                f"{len(self)} item(ns) - {formatar_dinheiro(self.valor_total)}")

    def __repr__(self):
        return f"Pedido(id={self._id!r}, cliente={self._cliente.nome!r}, status={self.status.name}, itens={len(self)})"

    def __eq__(self, outro):
        if not isinstance(outro, Pedido):
            return NotImplemented
        if self is outro:
            return True
        return self._id is not None and self._id == outro._id

    def __hash__(self):
        return hash(self._id) if self._id is not None else id(self)


def _zero():
    return Decimal("0.00")


def _fmt(valor):
    return formatar_dinheiro(valor) if isinstance(valor, Decimal) else str(valor)


def _fmt_previsao(valor):
    return formatar_data_hora(valor) if valor else "sem previsão"
