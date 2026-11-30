"""Exceções do domínio do AfiaFácil."""


class AfiaFacilError(Exception):
    """Erro base do sistema."""


class ValidacaoError(AfiaFacilError, ValueError):
    """Dado inválido (campo vazio, valor negativo, formato errado...)."""


class RegraDeNegocioError(AfiaFacilError):
    """Operação que viola uma regra de negócio (RN)."""


class TransicaoInvalidaError(RegraDeNegocioError):
    """Mudança de status que não segue o fluxo permitido (RN05)."""


class ClienteDuplicadoError(RegraDeNegocioError):
    """Aviso de duplicidade evidente no cadastro de clientes (RF01)."""

    def __init__(self, mensagem, existentes=()):
        super().__init__(mensagem)
        self.existentes = tuple(existentes)


class PermissaoNegadaError(AfiaFacilError):
    """Usuário sem permissão para a ação (RN08 e RN09)."""


class AutenticacaoError(AfiaFacilError):
    """Login ou senha incorretos, ou usuário inativo."""


class NaoEncontradoError(AfiaFacilError, LookupError):
    """Registro inexistente."""


class PersistenciaError(AfiaFacilError):
    """Falha ao ler ou gravar o arquivo de dados."""
