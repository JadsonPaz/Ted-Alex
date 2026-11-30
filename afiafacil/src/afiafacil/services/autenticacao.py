from ..exceptions import AutenticacaoError
from .base import ServicoBase


class AutenticacaoService(ServicoBase):
    def entrar(self, login, senha):
        usuario = self._banco.usuarios.buscar_por_login(login)
        if usuario is None or not usuario.verificar_senha(senha):
            raise AutenticacaoError("Login ou senha incorretos.")
        if not usuario.ativo:
            raise AutenticacaoError("Este usuário está inativo.")
        return usuario
