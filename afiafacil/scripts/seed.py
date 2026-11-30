"""Cria o arquivo de dados com a carga inicial (dados do protótipo + usuários padrão).

Uso:
    python scripts/seed.py                      # cria data/afiafacil.json
    python scripts/seed.py --db outro.json      # escolhe o arquivo
    python scripts/seed.py --recriar            # apaga o arquivo existente e cria de novo
"""
import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from afiafacil.exceptions import AfiaFacilError  # noqa: E402
from afiafacil.persistence import Banco, carregar_dados_iniciais  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description="Carga inicial do AfiaFácil")
    parser.add_argument("--db", default=str(RAIZ / "data" / "afiafacil.json"), help="arquivo de dados (JSON)")
    parser.add_argument("--recriar", action="store_true", help="apaga o arquivo existente antes de criar")
    parser.add_argument("--senha-admin", default="admin123")
    parser.add_argument("--senha-colaborador", default="colab123")
    args = parser.parse_args(argv)

    caminho = Path(args.db)
    if args.recriar and caminho.exists():
        caminho.unlink()
    try:
        banco = Banco(caminho)
        carregar_dados_iniciais(banco, senha_admin=args.senha_admin, senha_colaborador=args.senha_colaborador)
    except AfiaFacilError as erro:
        print(f"Erro: {erro}")
        return 1
    print(f"Dados criados em {caminho}")
    print(f"  {len(banco.clientes)} clientes, {len(banco.pedidos)} pedidos, "
          f"{len(banco.movimentacoes)} movimentações, {len(banco.usuarios)} usuários")
    print("  Acessos: admin / colaborador (senhas informadas no README)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
