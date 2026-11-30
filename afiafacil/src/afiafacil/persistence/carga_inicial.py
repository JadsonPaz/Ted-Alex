"""Carga inicial: dados de demonstração do protótipo (TED 2) e contas de acesso."""
import json
from pathlib import Path

from ..exceptions import PersistenciaError, RegraDeNegocioError
from ..models import Usuario

RAIZ_PROJETO = Path(__file__).resolve().parents[3]
ARQUIVO_DADOS_INICIAIS = RAIZ_PROJETO / "data" / "dados_iniciais.json"


def carregar_dados_iniciais(banco, caminho=None, *, senha_admin="admin123", senha_colaborador="colab123"):
    """Preenche um banco vazio com clientes, pedidos e movimentações de exemplo e cria os dois usuários padrão."""
    if not banco.esta_vazio():
        raise RegraDeNegocioError("O banco já possui dados; a carga inicial só pode ser feita em um banco vazio.")
    caminho = Path(caminho) if caminho else ARQUIVO_DADOS_INICIAIS
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except (OSError, json.JSONDecodeError) as erro:
        raise PersistenciaError(f"Não foi possível ler os dados iniciais em {caminho}: {erro}") from erro
    banco.importar(dados)
    banco.usuarios.adicionar(Usuario.criar("Administrador", "Administrador", "admin", senha_admin))
    banco.usuarios.adicionar(Usuario.criar("Colaborador", "Colaborador", "colaborador", senha_colaborador))
    return banco
