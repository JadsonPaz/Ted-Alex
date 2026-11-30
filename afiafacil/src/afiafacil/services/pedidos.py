"""RF02 a RF07, RF11 e RF12: pedidos, itens, status, comunicação, entrega, edição e cancelamento."""
from ..exceptions import ValidacaoError
from ..models import Acao, Comunicacao, Item, Pedido, StatusItem
from .base import ServicoBase


class PedidoService(ServicoBase):
    def __init__(self, banco, financeiro, relogio=None):
        super().__init__(banco, relogio)
        self._financeiro = financeiro

    # ----- cadastro e consulta -----
    def criar(self, usuario, cliente_id, itens, previsao=None, observacoes="", observacao_previsao=""):
        """`itens` é uma lista de dicionários com tipo, descricao, valor e (opcional) observacao_estado."""
        self._autorizar(usuario, Acao.REGISTRAR_PEDIDO)
        cliente = self._banco.clientes.obter(cliente_id)
        objetos = []
        for dados in itens or []:
            objetos.append(Item(dados.get("tipo"), dados.get("descricao"), dados.get("valor", 0),
                                observacao_estado=dados.get("observacao_estado", "")))
        pedido = Pedido(cliente, objetos, previsao, observacoes, data_abertura=self._relogio().date(),
                        observacao_previsao=observacao_previsao)
        return self._banco.pedidos.adicionar(pedido)

    def obter(self, usuario, pedido_id):
        self._autorizar(usuario, Acao.CONSULTAR)
        return self._banco.pedidos.obter(pedido_id)

    def listar(self, usuario, status=None, termo=None):
        self._autorizar(usuario, Acao.CONSULTAR)
        pedidos = self._banco.pedidos.listar()
        if status is not None:
            status = StatusItem.de_texto(status)
            pedidos = [p for p in pedidos if p.status is status]
        if termo:
            termo = str(termo).strip().casefold().lstrip("#")
            pedidos = [p for p in pedidos if termo in str(p.id) or termo in p.cliente.nome.casefold()
                       or any(termo in i.descricao.casefold() for i in p.itens)]
        return sorted(pedidos, key=lambda p: p.id, reverse=True)

    def resumo_por_status(self, usuario):
        self._autorizar(usuario, Acao.CONSULTAR)
        contagem = {status: 0 for status in StatusItem}
        for pedido in self._banco.pedidos.listar():
            contagem[pedido.status] += 1
        return contagem

    # ----- status (RN09: só o administrador) -----
    def mudar_status_item(self, usuario, pedido_id, item_id, novo_status):
        self._autorizar(usuario, Acao.ALTERAR_STATUS)
        pedido = self._banco.pedidos.obter(pedido_id)
        pedido.mudar_status_item(int(item_id), novo_status)
        self._banco.pedidos.atualizar(pedido)
        return pedido

    def avancar(self, usuario, pedido_id, novo_status):
        self._autorizar(usuario, Acao.ALTERAR_STATUS)
        pedido = self._banco.pedidos.obter(pedido_id)
        pedido.avancar(novo_status)
        self._banco.pedidos.atualizar(pedido)
        return pedido

    # ----- comunicação e entrega -----
    def registrar_comunicacao(self, usuario, pedido_id, canal, observacao=""):
        self._autorizar(usuario, Acao.REGISTRAR_COMUNICACAO)
        pedido = self._banco.pedidos.obter(pedido_id)
        comunicacao = Comunicacao(self._relogio(), canal, usuario.nome, observacao)
        pedido.registrar_comunicacao(comunicacao)
        self._banco.pedidos.atualizar(pedido)
        return comunicacao

    def confirmar_entrega(self, usuario, pedido_id, confirmado_por, forma_pagamento="", registrar_pagamento=True):
        """RN10: exige quem confirmou. Se ainda houver valor a receber, lança o recebimento."""
        self._autorizar(usuario, Acao.CONFIRMAR_ENTREGA)
        pedido = self._banco.pedidos.obter(pedido_id)
        pedido.confirmar_entrega(confirmado_por, self._relogio().date())
        self._banco.pedidos.atualizar(pedido)
        recebimento = None
        a_receber = self._financeiro.valor_a_receber(pedido)
        if registrar_pagamento and a_receber > 0:
            recebimento = self._financeiro._lancar(
                "recebimento", a_receber, f"Pagamento recebido na entrega - Pedido #{pedido.id} ({pedido.cliente.nome})",
                self._relogio().date(), forma_pagamento, pedido.id)
        return pedido, recebimento

    # ----- edição e cancelamento -----
    def editar(self, usuario, pedido_id, **campos):
        """Aceita previsao, observacoes, observacao_previsao e itens (dicionário por código de item)."""
        self._autorizar(usuario, Acao.EDITAR_PEDIDO)
        pedido = self._banco.pedidos.obter(pedido_id)
        pedido.editar(usuario.nome, quando=self._relogio(), **campos)
        self._banco.pedidos.atualizar(pedido)
        return pedido

    def adicionar_item(self, usuario, pedido_id, tipo, descricao, valor, observacao_estado=""):
        self._autorizar(usuario, Acao.EDITAR_PEDIDO)
        pedido = self._banco.pedidos.obter(pedido_id)
        item = Item(tipo, descricao, valor, observacao_estado=observacao_estado)
        pedido.adicionar_item(item, usuario.nome, self._relogio())
        self._banco.pedidos.atualizar(pedido)
        return item

    def remover_item(self, usuario, pedido_id, item_id):
        self._autorizar(usuario, Acao.EDITAR_PEDIDO)
        pedido = self._banco.pedidos.obter(pedido_id)
        item = pedido.remover_item(int(item_id), usuario.nome, self._relogio())
        self._banco.pedidos.atualizar(pedido)
        return item

    def cancelar(self, usuario, pedido_id, motivo=""):
        """RN12: o pedido continua no histórico. Se houver valor pago, a devolução é um novo lançamento."""
        self._autorizar(usuario, Acao.CANCELAR_PEDIDO)
        pedido = self._banco.pedidos.obter(pedido_id)
        pedido.cancelar(motivo)
        self._banco.pedidos.atualizar(pedido)
        return pedido

    def valor_pago(self, pedido):
        return self._financeiro.valor_pago_liquido(pedido)
