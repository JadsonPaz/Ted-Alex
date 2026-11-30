"""Enumerações do sistema: status, tipos de movimentação, perfis e ações."""
from enum import Enum

from ..exceptions import ValidacaoError


def _normalizar(texto):
    return str(texto).strip().casefold().replace("ç", "c").replace("ã", "a").replace("_", " ")


class StatusItem(Enum):
    RECEBIDO = "Recebido"
    EM_AFIACAO = "Em afiação"
    PRONTO = "Pronto"
    ENTREGUE = "Entregue"
    CANCELADO = "Cancelado"

    @classmethod
    def de_texto(cls, texto):
        """Aceita o rótulo ('Em afiação') ou o nome ('EM_AFIACAO'), sem diferenciar maiúsculas."""
        if isinstance(texto, cls):
            return texto
        chave = _normalizar(texto)
        for status in cls:
            if chave in (_normalizar(status.value), _normalizar(status.name)):
                return status
        validos = ", ".join(s.value for s in cls)
        raise ValidacaoError(f"Status inválido: '{texto}'. Use um destes: {validos}.")

    @property
    def proximo(self):
        if self in _FLUXO and _FLUXO.index(self) < len(_FLUXO) - 1:
            return _FLUXO[_FLUXO.index(self) + 1]
        return None

    @property
    def anterior(self):
        if self in _FLUXO and _FLUXO.index(self) > 0:
            return _FLUXO[_FLUXO.index(self) - 1]
        return None

    @property
    def final(self):
        return self in (StatusItem.ENTREGUE, StatusItem.CANCELADO)

    def pode_ir_para(self, novo):
        """Fluxo: Recebido, Em afiação, Pronto, Entregue. Cancelado vale para qualquer etapa não final."""
        if self.final:
            return False
        if novo is StatusItem.CANCELADO:
            return True
        return novo is self.proximo


_FLUXO = (StatusItem.RECEBIDO, StatusItem.EM_AFIACAO, StatusItem.PRONTO, StatusItem.ENTREGUE)


class TipoMovimentacao(Enum):
    RECEBIMENTO = "Recebimento"
    GASTO = "Gasto"
    DEVOLUCAO = "Devolução"

    @classmethod
    def de_texto(cls, texto):
        if isinstance(texto, cls):
            return texto
        chave = _normalizar(texto)
        for tipo in cls:
            if chave in (_normalizar(tipo.value), _normalizar(tipo.name)):
                return tipo
        raise ValidacaoError(f"Tipo de movimentação inválido: '{texto}'.")


class CanalComunicacao(Enum):
    WHATSAPP = "WhatsApp"
    TELEFONE = "Telefone"
    PRESENCIAL = "Presencial"
    OUTRO = "Outro"

    @classmethod
    def de_texto(cls, texto):
        if isinstance(texto, cls):
            return texto
        chave = _normalizar(texto)
        for canal in cls:
            if chave in (_normalizar(canal.value), _normalizar(canal.name)):
                return canal
        raise ValidacaoError(f"Canal inválido: '{texto}'. Use: {', '.join(c.value for c in cls)}.")


class Perfil(Enum):
    ADMINISTRADOR = "Administrador"
    COLABORADOR = "Colaborador"

    @classmethod
    def de_texto(cls, texto):
        if isinstance(texto, cls):
            return texto
        chave = _normalizar(texto)
        for perfil in cls:
            if chave in (_normalizar(perfil.value), _normalizar(perfil.name)):
                return perfil
        raise ValidacaoError(f"Perfil inválido: '{texto}'.")


class Acao(Enum):
    """Ações controladas por permissão (RN08 e RN09)."""
    CONSULTAR = "consultar clientes e pedidos"
    CADASTRAR_CLIENTE = "cadastrar clientes"
    REGISTRAR_PEDIDO = "registrar pedidos"
    ALTERAR_STATUS = "alterar status"
    REGISTRAR_COMUNICACAO = "registrar comunicação"
    CONFIRMAR_ENTREGA = "confirmar entrega"
    EDITAR_PEDIDO = "editar pedidos"
    CANCELAR_PEDIDO = "cancelar pedidos"
    REGISTRAR_FINANCEIRO = "registrar movimentações financeiras"
    CONSULTAR_FINANCEIRO = "consultar o financeiro"
    EXCLUIR_CLIENTE = "excluir clientes"
    GERENCIAR_USUARIOS = "gerenciar usuários"
