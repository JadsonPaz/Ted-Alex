"""Conversão entre objetos do domínio e dicionários JSON."""
from datetime import datetime

from ..exceptions import PersistenciaError
from ..models import (Cliente, Comunicacao, Item, Movimentacao, Pedido, RegistroAlteracao, StatusItem,
                      TipoMovimentacao)
from ..models.usuario import classe_do_perfil
from ..models._util import para_data, para_data_hora


def _data_hora(valor):
    return para_data_hora(valor).isoformat(timespec="seconds")


# ---------- clientes ----------
def cliente_para_dict(cliente):
    return {"id": cliente.id, "nome": cliente.nome, "telefone": cliente.telefone,
            "observacoes": cliente.observacoes, "cadastrado_em": cliente.cadastrado_em.isoformat()}


def dict_para_cliente(d):
    return Cliente(d["nome"], d["telefone"], d.get("observacoes", ""), id=d["id"],
                   cadastrado_em=para_data(d["cadastrado_em"]) if d.get("cadastrado_em") else None)


# ---------- usuários ----------
def usuario_para_dict(usuario):
    return {"id": usuario.id, "nome": usuario.nome, "login": usuario.login, "perfil": usuario.perfil.value,
            "ativo": usuario.ativo, "salt": usuario.salt, "senha_hash": usuario.senha_hash}


def dict_para_usuario(d):
    classe = classe_do_perfil(d["perfil"])
    return classe(d["nome"], d["login"], senha_hash=d["senha_hash"], salt=d["salt"],
                  ativo=d.get("ativo", True), id=d["id"])


# ---------- pedidos ----------
def item_para_dict(item):
    return {"id": item.id, "tipo": item.tipo, "descricao": item.descricao, "valor": str(item.valor),
            "status": item.status.value, "observacao_estado": item.observacao_estado}


def dict_para_item(d):
    return Item(d["tipo"], d["descricao"], d["valor"], status=StatusItem.de_texto(d["status"]),
                observacao_estado=d.get("observacao_estado", ""), id=d["id"])


def pedido_para_dict(pedido):
    return {
        "id": pedido.id,
        "cliente_id": pedido.cliente.id,
        "data_abertura": pedido.data_abertura.isoformat(),
        "previsao": _data_hora(pedido.previsao) if pedido.previsao else None,
        "observacao_previsao": pedido.observacao_previsao,
        "observacoes": pedido.observacoes,
        "motivo_cancelamento": pedido.motivo_cancelamento,
        "data_entrega": pedido.data_entrega.isoformat() if pedido.data_entrega else None,
        "entrega_confirmada_por": pedido.entrega_confirmada_por,
        "itens": [item_para_dict(i) for i in pedido.itens],
        "comunicacoes": [{"data": _data_hora(c.data), "canal": c.canal.value, "responsavel": c.responsavel,
                          "observacao": c.observacao} for c in pedido.comunicacoes],
        "historico": [{"data": _data_hora(h.data), "usuario": h.usuario, "resumo": h.resumo}
                      for h in pedido.historico],
    }


def dict_para_pedido(d, cliente):
    return Pedido(
        cliente,
        [dict_para_item(i) for i in d["itens"]],
        d.get("previsao"),
        d.get("observacoes", ""),
        id=d["id"],
        data_abertura=d.get("data_abertura"),
        observacao_previsao=d.get("observacao_previsao", ""),
        motivo_cancelamento=d.get("motivo_cancelamento"),
        data_entrega=d.get("data_entrega"),
        entrega_confirmada_por=d.get("entrega_confirmada_por"),
        comunicacoes=[Comunicacao(para_data_hora(c["data"]), c["canal"], c["responsavel"], c.get("observacao", ""))
                      for c in d.get("comunicacoes", [])],
        historico=[RegistroAlteracao(para_data_hora(h["data"]), h["usuario"], h["resumo"])
                   for h in d.get("historico", [])],
    )


# ---------- movimentações ----------
def movimentacao_para_dict(mov):
    return {"id": mov.id, "tipo": mov.tipo.value, "valor": str(mov.valor), "descricao": mov.descricao,
            "data": mov.data.isoformat(), "forma_pagamento": mov.forma_pagamento,
            "pedido_id": mov.pedido.id if mov.pedido else None}


def dict_para_movimentacao(d, pedido=None):
    mov = Movimentacao.criar(TipoMovimentacao.de_texto(d["tipo"]), d["valor"], d["descricao"], d.get("data"),
                             d.get("forma_pagamento", ""), pedido)
    mov.atribuir_id(d["id"])
    return mov


def validar_chaves(d, chaves, contexto):
    faltando = [c for c in chaves if c not in d]
    if faltando:
        raise PersistenciaError(f"Registro de {contexto} sem os campos: {', '.join(faltando)}.")
