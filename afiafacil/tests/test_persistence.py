import json
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from afiafacil.exceptions import NaoEncontradoError, PersistenciaError, RegraDeNegocioError
from afiafacil.models import Cliente, Item, Pedido, Recebimento, StatusItem, Usuario
from afiafacil.persistence import ArmazenamentoJSON, Banco, carregar_dados_iniciais
from afiafacil.services import Sistema

from ._apoio import criar_sistema


class BaseArquivo(unittest.TestCase):
    def setUp(self):
        self._pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self._pasta.cleanup)
        self.caminho = Path(self._pasta.name) / "dados" / "afiafacil.json"


class TestArmazenamento(BaseArquivo):
    def test_arquivo_inexistente_devolve_vazio(self):
        self.assertEqual(ArmazenamentoJSON(self.caminho).carregar(), {})

    def test_salvar_e_carregar_cria_a_pasta(self):
        arm = ArmazenamentoJSON(self.caminho)
        arm.salvar({"clientes": [{"nome": "Ação"}]})
        self.assertTrue(arm.existe())
        self.assertEqual(arm.carregar()["clientes"][0]["nome"], "Ação")
        self.assertFalse(self.caminho.with_suffix(".json.tmp").exists())

    def test_arquivo_corrompido(self):
        self.caminho.parent.mkdir(parents=True)
        self.caminho.write_text("{ isso não é json", encoding="utf-8")
        with self.assertRaises(PersistenciaError):
            ArmazenamentoJSON(self.caminho).carregar()

    def test_formato_inesperado(self):
        self.caminho.parent.mkdir(parents=True)
        self.caminho.write_text("[1, 2, 3]", encoding="utf-8")
        with self.assertRaises(PersistenciaError):
            ArmazenamentoJSON(self.caminho).carregar()

    def test_backup_e_restauracao(self):
        arm = ArmazenamentoJSON(self.caminho)
        with self.assertRaises(PersistenciaError):
            arm.criar_backup()
        arm.salvar({"clientes": [{"nome": "Original"}]})
        copia = arm.criar_backup()
        self.assertTrue(copia.exists())
        self.assertEqual(len(arm.listar_backups()), 1)

        # altera o arquivo original
        arm.salvar({"clientes": [{"nome": "Modificado"}]})
        self.assertEqual(arm.carregar()["clientes"][0]["nome"], "Modificado")

        # restaura do backup
        dados = arm.restaurar_backup(copia)
        self.assertEqual(dados["clientes"][0]["nome"], "Original")
        self.assertEqual(arm.carregar()["clientes"][0]["nome"], "Original")

    def test_restaurar_backup_invalido_ou_inexistente(self):
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        arm = ArmazenamentoJSON(self.caminho)
        with self.assertRaises(PersistenciaError):
            arm.restaurar_backup(self.caminho.parent / "fantasma.bak")
        corrompido = self.caminho.parent / "corrompido.bak"
        corrompido.write_text("invalido", encoding="utf-8")
        with self.assertRaises(PersistenciaError):
            arm.restaurar_backup(corrompido)


class TestBanco(BaseArquivo):
    def test_dados_sobrevivem_ao_reabrir(self):
        s, admin, colab, relogio = criar_sistema(self.caminho)
        cliente = s.clientes.cadastrar(admin, "Maria Souza", "(11) 98765-4321", "fio fino")
        pedido = s.pedidos.criar(admin, cliente.id, [
            {"tipo": "Alicate", "descricao": "Mundial 777", "valor": "15,00", "observacao_estado": "mola frouxa"},
            {"tipo": "Tesoura", "descricao": "Ponta curva", "valor": "20,00"}], "2026-11-25 17:30".replace(" ", "T"), "urgente")
        s.pedidos.avancar(admin, pedido.id, "Em afiação")
        s.pedidos.avancar(admin, pedido.id, "Pronto")
        s.pedidos.registrar_comunicacao(admin, pedido.id, "WhatsApp", "avisado")
        s.pedidos.editar(admin, pedido.id, observacoes="muito urgente")
        s.financeiro.lancar(admin, "Recebimento", 10, "sinal", forma_pagamento="Pix", pedido_id=pedido.id)

        b = Banco(self.caminho)
        c2 = b.clientes.obter(cliente.id)
        self.assertEqual((c2.nome, c2.telefone, c2.observacoes), ("Maria Souza", "(11) 98765-4321", "fio fino"))
        p2 = b.pedidos.obter(pedido.id)
        self.assertIs(p2.cliente, c2)
        self.assertIn(p2, c2.pedidos)
        self.assertEqual(p2.previsao, datetime(2026, 11, 25, 17, 30))
        self.assertEqual(p2.observacoes, "muito urgente")
        self.assertIs(p2.status, StatusItem.PRONTO)
        self.assertEqual([i.valor for i in p2.itens], [Decimal("15.00"), Decimal("20.00")])
        self.assertEqual(p2.itens[0].observacao_estado, "mola frouxa")
        self.assertEqual((p2.comunicacoes[0].canal.value, p2.comunicacoes[0].responsavel), ("WhatsApp", "Dona Ana"))
        self.assertEqual(p2.historico[0].usuario, "Dona Ana")
        m2 = b.movimentacoes.listar()[0]
        self.assertIs(m2.pedido, p2)
        self.assertEqual((m2.tipo.value, m2.valor, m2.forma_pagamento), ("Recebimento", Decimal("10.00"), "Pix"))

    def test_usuarios_mantem_senha_protegida(self):
        s, admin, colab, _ = criar_sistema(self.caminho)
        texto = self.caminho.read_text(encoding="utf-8")
        self.assertNotIn("admin123", texto)
        self.assertNotIn("senha123", texto)
        b = Banco(self.caminho)
        u = b.usuarios.buscar_por_login("joao")
        self.assertTrue(u.verificar_senha("senha123"))
        self.assertFalse(u.verificar_senha("errada"))
        self.assertEqual(type(u).__name__, "Colaborador")

    def test_tentativas_negadas_sao_gravadas(self):
        s, admin, colab, relogio = criar_sistema(self.caminho)
        s.banco.registrar_tentativa_negada("joao", "alterar status", relogio.agora)
        t = Banco(self.caminho).tentativas_negadas[0]
        self.assertEqual((t.login, t.acao, t.data), ("joao", "alterar status", relogio.agora))

    def test_ids_continuam_depois_de_reabrir(self):
        s, admin, _, _ = criar_sistema(self.caminho)
        s.clientes.cadastrar(admin, "Maria", "(11) 98765-4321")
        s2 = Sistema(self.caminho)
        novo = s2.clientes.cadastrar(s2.banco.usuarios.buscar_por_login("admin"), "Joana", "(11) 99123-4567")
        self.assertEqual(novo.id, 2)

    def test_banco_fazer_backup_e_restaurar(self):
        s, admin, _, _ = criar_sistema(self.caminho)
        s.clientes.cadastrar(admin, "Cliente Inicial", "(11) 98765-4321")
        backup = s.banco.fazer_backup()
        self.assertTrue(backup.exists())
        self.assertFalse(backup.with_suffix(backup.suffix + ".tmp").exists())
        self.assertIn(backup, s.banco.listar_backups())

        # altera dados
        s.clientes.cadastrar(admin, "Cliente Depois", "(11) 91234-5678")
        self.assertEqual(len(s.banco.clientes), 2)

        # restaura
        s.banco.restaurar_backup(backup)
        self.assertEqual(len(s.banco.clientes), 1)
        self.assertEqual(s.banco.clientes.obter(1).nome, "Cliente Inicial")

    def test_restauracao_invalida_preserva_arquivo_principal_e_memoria(self):
        s, admin, _, _ = criar_sistema(self.caminho)
        s.clientes.cadastrar(admin, "Cliente Seguro", "(11) 98765-4321")
        conteudo_original = self.caminho.read_text(encoding="utf-8")

        casos_invalidos = [
            ("json_invalido.bak", "{ json quebrado"),
            ("lista.bak", "[1, 2, 3]"),
            ("estrutura_incompativel.bak", json.dumps({"outro_sistema": True})),
            ("colecao_tipo_errado.bak", json.dumps({
                "usuarios": [], "clientes": "nao_e_lista", "pedidos": [], "movimentacoes": []
            })),
            ("cliente_sem_campos.bak", json.dumps({
                "usuarios": [], "clientes": [{"id": 1}], "pedidos": [], "movimentacoes": []
            })),
            ("pedido_cliente_inexistente.bak", json.dumps({
                "usuarios": [],
                "clientes": [],
                "pedidos": [{
                    "id": 101, "cliente_id": 999, "data_abertura": "2026-10-01",
                    "itens": [{"id": 1, "tipo": "A", "descricao": "B", "valor": "10.00", "status": "Recebido"}]
                }],
                "movimentacoes": []
            })),
        ]

        for nome_arquivo, payload in casos_invalidos:
            with self.subTest(caso=nome_arquivo):
                arq_bak = self.caminho.parent / nome_arquivo
                arq_bak.write_text(payload, encoding="utf-8")
                with self.assertRaises(PersistenciaError):
                    s.banco.restaurar_backup(arq_bak)
                # Garante que nem o arquivo principal nem o estado em memória foram modificados
                self.assertEqual(self.caminho.read_text(encoding="utf-8"), conteudo_original)
                self.assertEqual(len(s.banco.clientes), 1)
                self.assertEqual(s.banco.clientes.obter(1).nome, "Cliente Seguro")

    def test_crud_de_clientes(self):
        b = Banco(self.caminho)
        c = b.clientes.adicionar(Cliente("Maria", "(11) 98765-4321"))
        c.nome = "Maria Souza"
        b.clientes.atualizar(c)
        self.assertEqual(Banco(self.caminho).clientes.obter(c.id).nome, "Maria Souza")
        b.clientes.remover(c.id)
        self.assertEqual(len(Banco(self.caminho).clientes), 0)
        with self.assertRaises(NaoEncontradoError):
            b.clientes.obter(c.id)
        with self.assertRaises(NaoEncontradoError):
            b.clientes.remover(c.id)

    def test_atualizar_objeto_nao_cadastrado(self):
        b = Banco()
        with self.assertRaises(NaoEncontradoError):
            b.clientes.atualizar(Cliente("Maria", "(11) 98765-4321"))

    def test_pedidos_comecam_em_101_e_nao_sao_excluidos(self):
        b = Banco()
        c = b.clientes.adicionar(Cliente("Maria", "(11) 98765-4321"))
        p = b.pedidos.adicionar(Pedido(c, [Item("Alicate", "X", 10)]))
        self.assertEqual(p.id, 101)
        with self.assertRaises(RegraDeNegocioError):
            b.pedidos.remover(p.id)
        self.assertEqual(b.pedidos.do_cliente(c), [p])

    def test_movimentacao_pode_ser_removida_no_repositorio(self):
        b = Banco()
        m = b.movimentacoes.adicionar(Recebimento(10, "x"))
        b.movimentacoes.remover(m.id)
        self.assertEqual(len(b.movimentacoes), 0)

    def test_login_duplicado_no_repositorio(self):
        b = Banco()
        b.usuarios.adicionar(Usuario.criar("Colaborador", "A", "joao", "senha123"))
        with self.assertRaises(RegraDeNegocioError):
            b.usuarios.adicionar(Usuario.criar("Colaborador", "B", "joao", "senha123"))

    def test_banco_em_memoria_nao_cria_arquivo(self):
        b = Banco()
        b.clientes.adicionar(Cliente("Maria", "(11) 98765-4321"))
        self.assertIsNone(b.caminho)
        self.assertFalse(b.esta_vazio())

    def test_registro_invalido_no_arquivo(self):
        self.caminho.parent.mkdir(parents=True)
        self.caminho.write_text(json.dumps({"clientes": [{"id": 1, "nome": "", "telefone": "1"}]}), encoding="utf-8")
        with self.assertRaises(PersistenciaError):
            Banco(self.caminho)

    def test_registro_sem_campos_obrigatorios(self):
        self.caminho.parent.mkdir(parents=True)
        self.caminho.write_text(json.dumps({"clientes": [{"id": 1}]}), encoding="utf-8")
        with self.assertRaises(PersistenciaError):
            Banco(self.caminho)

    def test_pedido_apontando_para_cliente_inexistente(self):
        self.caminho.parent.mkdir(parents=True)
        pedido = {"id": 101, "cliente_id": 7, "data_abertura": "2026-10-01",
                  "itens": [{"id": 1, "tipo": "A", "descricao": "B", "valor": "1", "status": "Recebido"}]}
        self.caminho.write_text(json.dumps({"pedidos": [pedido]}), encoding="utf-8")
        with self.assertRaises(PersistenciaError):
            Banco(self.caminho)


class TestCargaInicial(BaseArquivo):
    def setUp(self):
        super().setUp()
        Usuario.ITERACOES = 1000
        self.banco = Banco(self.caminho)
        carregar_dados_iniciais(self.banco)

    def test_quantidades(self):
        self.assertEqual((len(self.banco.clientes), len(self.banco.pedidos), len(self.banco.movimentacoes),
                          len(self.banco.usuarios)), (5, 5, 6, 2))

    def test_status_dos_pedidos_do_prototipo(self):
        status = {p.id: p.status.value for p in self.banco.pedidos.listar()}
        self.assertEqual(status, {101: "Pronto", 102: "Em afiação", 103: "Recebido", 104: "Entregue", 105: "Cancelado"})

    def test_pedido_cancelado_continua_no_historico(self):
        p = self.banco.pedidos.obter(105)
        self.assertIn("desgaste", p.motivo_cancelamento)
        self.assertIn(p, p.cliente.pedidos_cancelados())

    def test_totais_financeiros_batem_com_o_prototipo(self):
        s = Sistema(self.caminho)
        admin = s.banco.usuarios.buscar_por_login("admin")
        r = s.financeiro.resumo(admin)
        self.assertEqual((r.total_recebido, r.total_gasto, r.total_devolvido, r.saldo),
                         (Decimal("125.00"), Decimal("103.50"), Decimal("15.00"), Decimal("6.50")))

    def test_usuarios_padrao_conseguem_entrar(self):
        s = Sistema(self.caminho)
        self.assertEqual(s.autenticacao.entrar("admin", "admin123").perfil.value, "Administrador")
        self.assertEqual(s.autenticacao.entrar("colaborador", "colab123").perfil.value, "Colaborador")

    def test_carga_so_em_banco_vazio(self):
        with self.assertRaises(RegraDeNegocioError):
            carregar_dados_iniciais(self.banco)

    def test_senhas_personalizadas(self):
        banco = Banco()
        carregar_dados_iniciais(banco, senha_admin="outra-senha", senha_colaborador="outra-colab")
        self.assertTrue(banco.usuarios.buscar_por_login("admin").verificar_senha("outra-senha"))

    def test_arquivo_de_dados_iniciais_inexistente(self):
        with self.assertRaises(PersistenciaError):
            carregar_dados_iniciais(Banco(), self.caminho.parent / "nao_existe.json")


if __name__ == "__main__":
    unittest.main()
