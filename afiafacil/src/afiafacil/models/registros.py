"""Registros que fazem parte de um pedido: comunicação ao cliente e histórico de alterações."""
from dataclasses import dataclass
from datetime import datetime

from ._util import formatar_data_hora, texto_obrigatorio, texto_opcional
from .enums import CanalComunicacao


@dataclass(frozen=True)
class Comunicacao:
    """RF07: aviso de que o serviço está pronto."""
    data: datetime
    canal: CanalComunicacao
    responsavel: str
    observacao: str = ""

    def __post_init__(self):
        object.__setattr__(self, "canal", CanalComunicacao.de_texto(self.canal))
        object.__setattr__(self, "responsavel", texto_obrigatorio(self.responsavel, "responsável", 80))
        object.__setattr__(self, "observacao", texto_opcional(self.observacao))

    def __str__(self):
        return f"{formatar_data_hora(self.data)} via {self.canal.value} por {self.responsavel}"


@dataclass(frozen=True)
class RegistroAlteracao:
    """RN11: quem alterou o pedido, quando e o que mudou."""
    data: datetime
    usuario: str
    resumo: str

    def __post_init__(self):
        object.__setattr__(self, "usuario", texto_obrigatorio(self.usuario, "usuário", 80))
        object.__setattr__(self, "resumo", texto_obrigatorio(self.resumo, "resumo da alteração", 500))

    def __str__(self):
        return f"{formatar_data_hora(self.data)} - {self.usuario}: {self.resumo}"


@dataclass(frozen=True)
class TentativaNegada:
    """RF10: tentativa de usar uma função que o perfil não permite."""
    data: datetime
    login: str
    acao: str

    def __str__(self):
        return f"{formatar_data_hora(self.data)} - {self.login} tentou {self.acao}"
