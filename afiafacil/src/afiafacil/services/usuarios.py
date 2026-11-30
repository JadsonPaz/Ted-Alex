"""RF10: contas de colaboradores, criadas e gerenciadas pelo administrador."""
from ..exceptions import NaoEncontradoError, RegraDeNegocioError
from ..models import Acao, Perfil, Usuario
from .base import ServicoBase


class UsuarioService(ServicoBase):
    def criar(self, admin, perfil, nome, login, senha):
        self._autorizar(admin, Acao.GERENCIAR_USUARIOS)
        usuario = Usuario.criar(perfil, nome, login, senha)
        return self._banco.usuarios.adicionar(usuario)

    def criar_colaborador(self, admin, nome, login, senha):
        return self.criar(admin, Perfil.COLABORADOR, nome, login, senha)

    def listar(self, admin):
        self._autorizar(admin, Acao.GERENCIAR_USUARIOS)
        return self._banco.usuarios.listar()

    def _buscar(self, login):
        usuario = self._banco.usuarios.buscar_por_login(login)
        if usuario is None:
            raise NaoEncontradoError(f"Usuário '{login}' não encontrado.")
        return usuario

    def desativar(self, admin, login):
        self._autorizar(admin, Acao.GERENCIAR_USUARIOS)
        usuario = self._buscar(login)
        if usuario == admin:
            raise RegraDeNegocioError("Você não pode desativar a própria conta.")
        usuario.desativar()
        self._banco.usuarios.atualizar(usuario)
        return usuario

    def ativar(self, admin, login):
        self._autorizar(admin, Acao.GERENCIAR_USUARIOS)
        usuario = self._buscar(login)
        usuario.ativar()
        self._banco.usuarios.atualizar(usuario)
        return usuario
