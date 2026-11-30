"""Funções de apoio para validação e formatação usadas pelos modelos."""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from ..exceptions import ValidacaoError


def texto_obrigatorio(valor, campo, tamanho_max=None):
    if valor is None or not str(valor).strip():
        raise ValidacaoError(f"O campo '{campo}' é obrigatório.")
    texto = " ".join(str(valor).split())
    if tamanho_max and len(texto) > tamanho_max:
        raise ValidacaoError(f"O campo '{campo}' aceita no máximo {tamanho_max} caracteres.")
    return texto


def texto_opcional(valor):
    return " ".join(str(valor).split()) if valor else ""


def para_dinheiro(valor, campo="valor"):
    """Converte para Decimal com duas casas. Aceita int, float, str ('15,50') e Decimal."""
    if isinstance(valor, bool) or valor is None:
        raise ValidacaoError(f"O campo '{campo}' deve ser um número.")
    if isinstance(valor, str):
        texto = valor.strip().replace("R$", "").strip()
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        valor = texto
    try:
        numero = Decimal(str(valor))
    except InvalidOperation:
        raise ValidacaoError(f"O campo '{campo}' deve ser um número.") from None
    if not numero.is_finite():
        raise ValidacaoError(f"O campo '{campo}' deve ser um número.")
    return numero.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def formatar_dinheiro(valor):
    texto = f"{Decimal(valor):,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


def para_data(valor, campo="data"):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        raise ValidacaoError(f"O campo '{campo}' deve ser uma data válida (AAAA-MM-DD).") from None


def para_data_hora(valor, campo="data"):
    if isinstance(valor, datetime):
        return valor
    if isinstance(valor, date):
        return datetime.combine(valor, datetime.min.time())
    try:
        return datetime.fromisoformat(str(valor))
    except ValueError:
        raise ValidacaoError(f"O campo '{campo}' deve ser uma data/hora válida.") from None


def formatar_data(valor):
    return valor.strftime("%d/%m/%Y")


def formatar_data_hora(valor):
    if valor.hour == 0 and valor.minute == 0:
        return formatar_data(valor)
    return valor.strftime("%d/%m/%Y %H:%M")


def apenas_digitos(texto):
    return re.sub(r"\D", "", str(texto))
