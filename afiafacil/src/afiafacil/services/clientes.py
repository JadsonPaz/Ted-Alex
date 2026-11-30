"""RF01, RF05 e RF09: cadastro, consulta e histórico de clientes."""
import re
from collections import namedtuple

from ..exceptions import ClienteDuplicadoError, RegraDeNegocioError
from ..models import Acao, Cliente
from ..models._util import apenas_digitos
from .base import ServicoBase

HistoricoCliente = namedtuple("HistoricoCliente", "ativos entregues cancelados")


class ClienteService(ServicoBase):
    def cadastrar(self, usuario, nome, telefone, observacoes="", confirmar_duplicidade=False):
        self._autorizar(usuario, Acao.CADASTRAR_CLIENTE)
        cliente = Cliente(nome, telefone, observacoes)
        parecidos = self._parecidos(cliente)
        if parecidos and not confirmar_duplicidade:
            nomes = ", ".join(c.nome for c in parecidos)
            raise ClienteDuplicadoError(f"Já existe cliente com nome ou telefone iguais: {nomes}.", parecidos)
        return self._banco.clientes.adicionar(cliente)

    def _parecidos(self, novo):
        return [c for c in self._banco.clientes.listar()
                if c.telefone_numeros == novo.telefone_numeros or c.nome.casefold() == novo.nome.casefold()]

    def obter(self, usuario, cliente_id):
        self._autorizar(usuario, Acao.CONSULTAR)
        return self._banco.clientes.obter(cliente_id)

    def listar(self, usuario):
        self._autorizar(usuario, Acao.CONSULTAR)
        return self._banco.clientes.listar()

    def buscar(self, usuario, termo):
        """Procura por parte do nome ou do telefone."""
        self._autorizar(usuario, Acao.CONSULTAR)
        termo = (termo or "").strip()
        if not termo:
            return self._banco.clientes.listar()
        # só procura por telefone quando o termo parece um telefone (dígitos, espaços, parênteses, hífen)
        digitos = apenas_digitos(termo) if re.fullmatch(r"[\d\s()+-]+", termo) else ""
        achados = []
        for cliente in self._banco.clientes.listar():
            if termo.casefold() in cliente.nome.casefold() or (digitos and digitos in cliente.telefone_numeros):
                achados.append(cliente)
        return achados

    def historico(self, usuario, cliente_id):
        cliente = self.obter(usuario, cliente_id)
        return HistoricoCliente(cliente.pedidos_ativos(), cliente.pedidos_entregues(), cliente.pedidos_cancelados())

    def itens_do_cliente(self, usuario, cliente_id):
        """RF05: pares (pedido, item) de todos os pedidos do cliente."""
        cliente = self.obter(usuario, cliente_id)
        return [(pedido, item) for pedido in cliente.pedidos for item in pedido.itens]

    def excluir(self, usuario, cliente_id):
        """Só permite excluir cadastros sem pedidos, para não perder histórico."""
        self._autorizar(usuario, Acao.EXCLUIR_CLIENTE)
        cliente = self._banco.clientes.obter(cliente_id)
        if cliente.possui_pedidos():
            raise RegraDeNegocioError("Cliente com pedidos não pode ser excluído; o histórico deve ser preservado.")
        return self._banco.clientes.remover(cliente_id)
