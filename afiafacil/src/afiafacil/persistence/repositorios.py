"""Repositórios: guardam os objetos em memória e pedem ao Banco para gravar no arquivo."""
from abc import ABC, abstractmethod

from ..exceptions import AfiaFacilError, NaoEncontradoError, PersistenciaError, RegraDeNegocioError
from . import serializadores as ser


class Repositorio(ABC):
    colecao = ""
    PRIMEIRO_ID = 1

    def __init__(self, banco):
        self._banco = banco
        self._objetos = {}

    @abstractmethod
    def _serializar(self, objeto):
        ...

    @abstractmethod
    def _desserializar(self, registro):
        ...

    def _carregar(self, registros):
        self._objetos.clear()
        for registro in registros:
            try:
                objeto = self._desserializar(registro)
            except (KeyError, TypeError, AfiaFacilError) as erro:
                raise PersistenciaError(f"Registro inválido em '{self.colecao}': {erro!r}") from erro
            self._objetos[objeto.id] = objeto

    def _proximo_id(self):
        return max(self._objetos, default=self.PRIMEIRO_ID - 1) + 1

    def para_lista(self):
        return [self._serializar(o) for o in self.listar()]

    # ----- operações de persistência -----
    def adicionar(self, objeto):
        objeto.atribuir_id(self._proximo_id())
        self._objetos[objeto.id] = objeto
        self._banco.salvar()
        return objeto

    def atualizar(self, objeto):
        if self._objetos.get(objeto.id) is not objeto:
            raise NaoEncontradoError(f"{self.colecao}: registro {objeto.id} não encontrado.")
        self._banco.salvar()
        return objeto

    def remover(self, id):
        objeto = self.obter(id)
        del self._objetos[id]
        self._banco.salvar()
        return objeto

    def obter(self, id):
        try:
            return self._objetos[int(id)]
        except (KeyError, ValueError, TypeError):
            raise NaoEncontradoError(f"{self.colecao}: registro {id} não encontrado.") from None

    def listar(self):
        return [self._objetos[i] for i in sorted(self._objetos)]

    def __len__(self):
        return len(self._objetos)


class UsuarioRepositorio(Repositorio):
    colecao = "usuarios"

    def _serializar(self, usuario):
        return ser.usuario_para_dict(usuario)

    def _desserializar(self, registro):
        return ser.dict_para_usuario(registro)

    def adicionar(self, usuario):
        if self.buscar_por_login(usuario.login):
            raise RegraDeNegocioError(f"Já existe um usuário com o login '{usuario.login}'.")
        return super().adicionar(usuario)

    def buscar_por_login(self, login):
        login = str(login or "").strip().lower()
        return next((u for u in self._objetos.values() if u.login == login), None)


class ClienteRepositorio(Repositorio):
    colecao = "clientes"

    def _serializar(self, cliente):
        return ser.cliente_para_dict(cliente)

    def _desserializar(self, registro):
        return ser.dict_para_cliente(registro)


class PedidoRepositorio(Repositorio):
    colecao = "pedidos"
    PRIMEIRO_ID = 101  # mesma numeração do protótipo (#101, #102...)

    def _serializar(self, pedido):
        return ser.pedido_para_dict(pedido)

    def _desserializar(self, registro):
        cliente = self._banco.clientes.obter(registro["cliente_id"])
        return ser.dict_para_pedido(registro, cliente)

    def remover(self, id):
        raise RegraDeNegocioError("Pedidos não podem ser excluídos; use o cancelamento (RN12).")

    def do_cliente(self, cliente):
        return [p for p in self.listar() if p.cliente is cliente]


class MovimentacaoRepositorio(Repositorio):
    colecao = "movimentacoes"

    def _serializar(self, movimentacao):
        return ser.movimentacao_para_dict(movimentacao)

    def _desserializar(self, registro):
        pedido_id = registro.get("pedido_id")
        pedido = self._banco.pedidos.obter(pedido_id) if pedido_id is not None else None
        return ser.dict_para_movimentacao(registro, pedido)

    def do_pedido(self, pedido):
        return [m for m in self.listar() if m.pedido is pedido]
