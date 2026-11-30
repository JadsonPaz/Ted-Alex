"""Usuários do sistema. Usuario é abstrata; Administrador e Colaborador definem suas permissões."""
import hashlib
import hmac
import re
import secrets
from abc import ABC, abstractmethod

from ..exceptions import PermissaoNegadaError, ValidacaoError
from ._util import texto_obrigatorio
from .enums import Acao, Perfil

_LOGIN = re.compile(r"^[a-z0-9_.-]{3,30}$")


class Usuario(ABC):
    perfil: Perfil
    ITERACOES = 120_000  # custo do PBKDF2; os testes reduzem esse valor
    TAMANHO_MIN_SENHA = 6

    def __init__(self, nome, login, senha=None, *, senha_hash=None, salt=None, ativo=True, id=None):
        self._id = id
        self._nome = texto_obrigatorio(nome, "nome", 80)
        self._login = self._validar_login(login)
        self._ativo = bool(ativo)
        self._salt = None
        self._senha_hash = None
        if senha is not None:
            self.definir_senha(senha)
        elif senha_hash and salt:
            self._senha_hash, self._salt = senha_hash, salt
        else:
            raise ValidacaoError("Informe a senha do usuário.")

    # ----- encapsulamento -----
    @staticmethod
    def _validar_login(login):
        login = str(login or "").strip().lower()
        if not _LOGIN.match(login):
            raise ValidacaoError("Login inválido: use de 3 a 30 letras minúsculas, números, '.', '_' ou '-'.")
        return login

    @property
    def id(self):
        return self._id

    def atribuir_id(self, valor):
        if self._id is not None:
            raise ValidacaoError("O usuário já possui identificador.")
        self._id = valor

    @property
    def nome(self):
        return self._nome

    @nome.setter
    def nome(self, valor):
        self._nome = texto_obrigatorio(valor, "nome", 80)

    @property
    def login(self):
        return self._login

    @property
    def ativo(self):
        return self._ativo

    def desativar(self):
        self._ativo = False

    def ativar(self):
        self._ativo = True

    @property
    def senha_hash(self):
        return self._senha_hash

    @property
    def salt(self):
        return self._salt

    # ----- senha (RNF03: nunca em texto puro) -----
    def _calcular_hash(self, senha, salt):
        return hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), bytes.fromhex(salt), self.ITERACOES).hex()

    def definir_senha(self, senha):
        if not isinstance(senha, str) or len(senha) < self.TAMANHO_MIN_SENHA:
            raise ValidacaoError(f"A senha deve ter pelo menos {self.TAMANHO_MIN_SENHA} caracteres.")
        self._salt = secrets.token_hex(16)
        self._senha_hash = self._calcular_hash(senha, self._salt)

    def verificar_senha(self, senha):
        if not isinstance(senha, str):
            return False
        return hmac.compare_digest(self._calcular_hash(senha, self._salt), self._senha_hash)

    # ----- permissões (polimorfismo) -----
    @abstractmethod
    def acoes_permitidas(self):
        """Conjunto de ações que o perfil pode executar."""

    def pode(self, acao):
        return self._ativo and acao in self.acoes_permitidas()

    def exigir(self, acao):
        if not self._ativo:
            raise PermissaoNegadaError("Usuário inativo.")
        if not self.pode(acao):
            raise PermissaoNegadaError(
                f"O perfil {self.perfil.value} não tem permissão para {acao.value}."
            )

    # ----- métodos especiais -----
    def __str__(self):
        return f"{self._nome} ({self.perfil.value})"

    def __repr__(self):
        return f"{type(self).__name__}(login={self._login!r}, ativo={self._ativo})"

    def __eq__(self, outro):
        if not isinstance(outro, Usuario):
            return NotImplemented
        return self._login == outro._login

    def __hash__(self):
        return hash(self._login)

    @staticmethod
    def criar(perfil, nome, login, senha):
        """Fábrica: devolve Administrador ou Colaborador conforme o perfil."""
        return classe_do_perfil(perfil)(nome, login, senha)


class Administrador(Usuario):
    perfil = Perfil.ADMINISTRADOR

    def acoes_permitidas(self):
        return frozenset(Acao)


class Colaborador(Usuario):
    perfil = Perfil.COLABORADOR

    _ACOES = frozenset({Acao.CONSULTAR, Acao.CADASTRAR_CLIENTE, Acao.REGISTRAR_COMUNICACAO})

    def acoes_permitidas(self):
        return self._ACOES


def classe_do_perfil(perfil):
    perfil = Perfil.de_texto(perfil)
    return {Perfil.ADMINISTRADOR: Administrador, Perfil.COLABORADOR: Colaborador}[perfil]
