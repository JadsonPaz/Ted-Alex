"""RF08: recebimentos, gastos e devoluções."""
from dataclasses import dataclass
from decimal import Decimal

from ..models import Acao, Movimentacao, TipoMovimentacao
from .base import ServicoBase


@dataclass(frozen=True)
class ResumoFinanceiro:
    total_recebido: Decimal
    total_gasto: Decimal
    total_devolvido: Decimal

    @property
    def saldo(self):
        return self.total_recebido - self.total_gasto - self.total_devolvido


class FinanceiroService(ServicoBase):
    def lancar(self, usuario, tipo, valor, descricao, data=None, forma_pagamento="", pedido_id=None):
        self._autorizar(usuario, Acao.REGISTRAR_FINANCEIRO)
        return self._lancar(tipo, valor, descricao, data, forma_pagamento, pedido_id)

    def _lancar(self, tipo, valor, descricao, data=None, forma_pagamento="", pedido_id=None):
        pedido = self._banco.pedidos.obter(pedido_id) if pedido_id not in (None, "") else None
        movimentacao = Movimentacao.criar(tipo, valor, descricao, data or self._relogio().date(),
                                          forma_pagamento, pedido)
        return self._banco.movimentacoes.adicionar(movimentacao)

    def listar(self, usuario, tipo=None, pedido_id=None):
        self._autorizar(usuario, Acao.CONSULTAR_FINANCEIRO)
        lista = self._banco.movimentacoes.listar()
        if tipo is not None:
            tipo = TipoMovimentacao.de_texto(tipo)
            lista = [m for m in lista if m.tipo is tipo]
        if pedido_id is not None:
            lista = [m for m in lista if m.pedido is not None and m.pedido.id == int(pedido_id)]
        return sorted(lista, key=lambda m: (m.data, m.id), reverse=True)

    def resumo(self, usuario, ano=None, mes=None):
        """Totais por tipo; com ano e mês, considera só aquele mês."""
        self._autorizar(usuario, Acao.CONSULTAR_FINANCEIRO)
        totais = {tipo: Decimal("0.00") for tipo in TipoMovimentacao}
        for mov in self._banco.movimentacoes.listar():
            if ano is not None and mov.data.year != ano:
                continue
            if mes is not None and mov.data.month != mes:
                continue
            totais[mov.tipo] += mov.valor
        return ResumoFinanceiro(totais[TipoMovimentacao.RECEBIMENTO], totais[TipoMovimentacao.GASTO],
                                totais[TipoMovimentacao.DEVOLUCAO])

    # ----- apoio a pedidos (sem checagem de perfil: chamados por outros serviços) -----
    def valor_pago_liquido(self, pedido):
        """Recebimentos do pedido menos as devoluções dele."""
        total = Decimal("0.00")
        for mov in self._banco.movimentacoes.do_pedido(pedido):
            if mov.tipo is TipoMovimentacao.RECEBIMENTO:
                total += mov.valor
            elif mov.tipo is TipoMovimentacao.DEVOLUCAO:
                total -= mov.valor
        return total

    def valor_a_receber(self, pedido):
        return max(Decimal("0.00"), pedido.valor_a_cobrar - self.valor_pago_liquido(pedido))
