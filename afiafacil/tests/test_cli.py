import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from afiafacil.cli import AplicacaoCLI, main
from afiafacil.models import StatusItem

from ._apoio import criar_sistema


def executar(sistema, respostas):
    """Roda a CLI com respostas combinadas e devolve (código de saída, texto exibido)."""
    fila = iter(respostas)
    saida = []

    def entrada(prompt=""):
        try:
            return next(fila)
        except StopIteration:
            raise EOFError from None

    codigo = AplicacaoCLI(sistema, entrada, saida.append).executar()
    return codigo, "\n".join(saida)


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.s, self.admin, self.colab, _ = criar_sistema()

    def test_tres_logins_errados_encerram(self):
        codigo, texto = executar(self.s, ["admin", "x", "admin", "y", "admin", "z"])
        self.assertEqual(codigo, 1)
        self.assertIn("Login ou senha incorretos", texto)
        self.assertIn("Número máximo de tentativas", texto)

    def test_login_correto_e_saida(self):
        codigo, texto = executar(self.s, ["admin", "admin123", "0"])
        self.assertEqual(codigo, 0)
        self.assertIn("Bem-vindo(a), Dona Ana (Administrador)", texto)
        self.assertIn("Até logo!", texto)

    def test_fim_da_entrada_nao_quebra(self):
        codigo, _ = executar(self.s, ["admin", "admin123"])
        self.assertEqual(codigo, 0)

    def test_sessao_completa_do_administrador(self):
        respostas = [
            "admin", "admin123",
            # Clientes > Cadastrar
            "2", "1", "Maria Souza", "(11) 98765-4321", "", "0",
            # Pedidos > Novo pedido (dois itens, previsão e observação)
            "3", "1", "1",
            "Alicate", "Mundial 777", "15,00", "",
            "Tesoura", "Ponta curva", "20", "",
            "", "25/12/2026", "teste",
            # Avançar etapa: Em afiação, depois Pronto
            "4", "101", "Em afiação",
            "4", "101", "Pronto",
            # Comunicação ao cliente e confirmação da entrega
            "6", "101", "WhatsApp", "avisado",
            "7", "101", "Cliente", "Pix",
            "0", "0",
        ]
        codigo, texto = executar(self.s, respostas)
        self.assertEqual(codigo, 0)
        self.assertIn("Cliente cadastrado: [1]", texto)
        self.assertIn("Pedido criado: Pedido #101 - Maria Souza - Recebido - 2 item(ns) - R$ 35,00", texto)
        self.assertIn("Comunicação registrada", texto)
        self.assertIn("Recebimento lançado", texto)
        pedido = self.s.banco.pedidos.obter(101)
        self.assertIs(pedido.status, StatusItem.ENTREGUE)
        self.assertEqual(len(self.s.banco.movimentacoes), 1)

    def test_colaborador_bloqueado_e_registrado(self):
        self.s.clientes.cadastrar(self.admin, "Maria", "(11) 98765-4321")
        self.s.pedidos.criar(self.admin, 1, [{"tipo": "A", "descricao": "B", "valor": 10}])
        codigo, texto = executar(self.s, ["joao", "senha123", "3", "4", "101", "Em afiação", "0", "0"])
        self.assertIn("Erro: O perfil Colaborador não tem permissão para alterar status.", texto)
        self.assertEqual(self.s.banco.tentativas_negadas[0].login, "joao")
        self.assertIs(self.s.banco.pedidos.obter(101).status, StatusItem.RECEBIDO)

    def test_colaborador_bloqueado_ao_comunicar(self):
        self.s.clientes.cadastrar(self.admin, "Maria", "(11) 98765-4321")
        pedido = self.s.pedidos.criar(self.admin, 1, [{"tipo": "A", "descricao": "B", "valor": 10}])
        self.s.pedidos.avancar(self.admin, pedido.id, "Em afiação")
        self.s.pedidos.avancar(self.admin, pedido.id, "Pronto")
        _, texto = executar(self.s, ["joao", "senha123", "3", "6", "101", "WhatsApp", "", "0", "0"])
        self.assertIn("Erro: O perfil Colaborador não tem permissão para registrar comunicação.", texto)
        self.assertEqual(self.s.banco.tentativas_negadas[0].login, "joao")

    def test_colaborador_cria_pedido_pela_cli(self):
        self.s.clientes.cadastrar(self.admin, "Maria", "(11) 98765-4321")
        respostas = ["joao", "senha123", "3", "1", "1", "Tesoura", "Ponta fina", "25", "", "", "", "", "0", "0"]
        codigo, texto = executar(self.s, respostas)
        self.assertEqual(codigo, 0)
        self.assertIn("Pedido criado: Pedido #101 - Maria - Recebido - 1 item(ns) - R$ 25,00", texto)
        self.assertEqual(self.s.banco.tentativas_negadas, [])

    def test_aviso_de_duplicidade_e_recusa(self):
        self.s.clientes.cadastrar(self.admin, "Maria Souza", "(11) 98765-4321")
        _, texto = executar(self.s, ["admin", "admin123", "2", "1", "Maria Souza", "(11) 91111-2222", "", "n", "0", "0"])
        self.assertIn("Aviso: Já existe cliente", texto)
        self.assertEqual(len(self.s.banco.clientes), 1)

    def test_opcao_invalida_e_numero_invalido(self):
        _, texto = executar(self.s, ["admin", "admin123", "9", "abc", "3", "3", "abc", "0", "0"])
        self.assertIn("Opção inválida.", texto)
        self.assertIn("Erro: Informe um número válido.", texto)

    def test_cancelamento_oferece_devolucao(self):
        self.s.clientes.cadastrar(self.admin, "Maria", "(11) 98765-4321")
        self.s.pedidos.criar(self.admin, 1, [{"tipo": "A", "descricao": "B", "valor": 30}])
        self.s.financeiro.lancar(self.admin, "Recebimento", 30, "sinal", pedido_id=101)
        _, texto = executar(self.s, ["admin", "admin123", "3", "9", "101", "Desistiu", "s", "0", "0"])
        self.assertIn("Devolução lançada", texto)
        tipos = [m.tipo.value for m in self.s.banco.movimentacoes.listar()]
        self.assertEqual(tipos, ["Recebimento", "Devolução"])

    def test_painel_do_administrador_mostra_financeiro(self):
        self.s.financeiro.lancar(self.admin, "Recebimento", 50, "x")
        _, texto = executar(self.s, ["admin", "admin123", "1", "0"])
        self.assertIn("Pedidos por status:", texto)
        self.assertIn("Financeiro geral:", texto)
        self.assertIn("R$ 50,00", texto)

    def test_painel_do_colaborador_nao_mostra_financeiro(self):
        _, texto = executar(self.s, ["joao", "senha123", "1", "0"])
        self.assertIn("Pedidos por status:", texto)
        self.assertNotIn("Financeiro geral", texto)
        self.assertNotIn("Total recebido", texto)
        self.assertEqual(self.s.banco.tentativas_negadas, [])

    def test_letras_no_numero_do_pedido_do_financeiro_nao_derrubam_o_programa(self):
        respostas = ["admin", "admin123", "4", "3", "Gasto", "10", "lixas", "", "abc", "0", "0"]
        codigo, texto = executar(self.s, respostas)
        self.assertEqual(codigo, 0)
        self.assertIn("Erro: Informe um número válido ou deixe em branco.", texto)
        self.assertEqual(len(self.s.banco.movimentacoes), 0)

    def test_movimentacao_com_pedido_opcional_em_branco_e_informado(self):
        self.s.clientes.cadastrar(self.admin, "Maria", "(11) 98765-4321")
        self.s.pedidos.criar(self.admin, 1, [{"tipo": "A", "descricao": "B", "valor": 10}])
        respostas = ["admin", "admin123", "4", "3", "Gasto", "10", "lixas", "", "", "3", "Recebimento", "5", "sinal", "Pix", "#101",
                     "0", "0"]
        executar(self.s, respostas)
        movs = self.s.banco.movimentacoes.listar()
        self.assertEqual([(m.tipo.value, m.pedido.id if m.pedido else None) for m in movs],
                         [("Gasto", None), ("Recebimento", 101)])

    def test_letras_no_codigo_do_item_da_edicao_nao_derrubam_o_programa(self):
        self.s.clientes.cadastrar(self.admin, "Maria", "(11) 98765-4321")
        self.s.pedidos.criar(self.admin, 1, [{"tipo": "A", "descricao": "B", "valor": 10}])
        respostas = ["admin", "admin123", "3", "8", "101", "", "nova obs", "x", "0", "0"]
        codigo, texto = executar(self.s, respostas)
        self.assertEqual(codigo, 0)
        self.assertIn("Erro: Informe um número válido ou deixe em branco.", texto)
        self.assertEqual(self.s.banco.pedidos.obter(101).observacoes, "")  # nada foi alterado

    def test_ctrl_c_encerra_com_mensagem_e_sem_erro(self):
        def entrada(prompt=""):
            raise KeyboardInterrupt
        saida = []
        codigo = AplicacaoCLI(self.s, entrada, saida.append).executar()
        self.assertEqual(codigo, 0)
        self.assertIn("Até logo!", "\n".join(saida))

    def test_main_cria_dados_no_primeiro_uso(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "afiafacil.json"
            saida = StringIO()
            with patch("builtins.input", side_effect=["admin", "admin123", "0"]), redirect_stdout(saida):
                codigo = main(["--db", str(caminho)])
            self.assertEqual(codigo, 0)
            self.assertTrue(caminho.exists())
            self.assertIn("Primeiro uso", saida.getvalue())
            self.assertIn("Bem-vindo(a)", saida.getvalue())  # o login foi lido da entrada simulada

    def test_main_com_arquivo_corrompido(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "ruim.json"
            caminho.write_text("{nada", encoding="utf-8")
            saida = StringIO()
            with redirect_stdout(saida):
                codigo = main(["--db", str(caminho)])
            self.assertEqual(codigo, 1)
            self.assertIn("corrompido", saida.getvalue())


    def test_backup_cli_administrador(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "teste_cli.json"
            s, admin, _, _ = criar_sistema(caminho)
            s.clientes.cadastrar(admin, "Maria", "(11) 98765-4321")
            respostas = ["admin", "admin123", "5", "6", "", "0", "0"]
            codigo, texto = executar(s, respostas)
            self.assertEqual(codigo, 0)
            self.assertIn("Backup realizado com sucesso", texto)
            self.assertEqual(len(s.banco.listar_backups()), 1)

    def test_backup_cli_bloqueado_para_colaborador(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "teste_cli.json"
            s, _, _, _ = criar_sistema(caminho)
            respostas = ["joao", "senha123", "5", "6", "0", "0"]
            codigo, texto = executar(s, respostas)
            self.assertIn("Erro: O perfil Colaborador não tem permissão para gerenciar usuários.", texto)


if __name__ == "__main__":
    unittest.main()
