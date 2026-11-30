import unittest
from datetime import date, datetime
from decimal import Decimal

from afiafacil.exceptions import (PermissaoNegadaError, RegraDeNegocioError, TransicaoInvalidaError,
                                  ValidacaoError)
from afiafacil.models import (Acao, Administrador, CanalComunicacao, Cliente, Colaborador, Comunicacao,
                              Devolucao, Gasto, Item, Movimentacao, Pedido, Perfil, Recebimento, StatusItem,
                              TipoMovimentacao, Usuario)
from afiafacil.models._util import formatar_dinheiro, para_dinheiro

from ._apoio import criar_cliente, criar_pedido


class TestEnums(unittest.TestCase):
    def test_status_aceita_rotulo_nome_e_caixa(self):
        self.assertIs(StatusItem.de_texto("Em afiação"), StatusItem.EM_AFIACAO)
        self.assertIs(StatusItem.de_texto("em afiacao"), StatusItem.EM_AFIACAO)
        self.assertIs(StatusItem.de_texto("EM_AFIACAO"), StatusItem.EM_AFIACAO)
        self.assertIs(StatusItem.de_texto(StatusItem.PRONTO), StatusItem.PRONTO)

    def test_status_invalido(self):
        with self.assertRaises(ValidacaoError):
            StatusItem.de_texto("Perdido")

    def test_cinco_status_da_rn05(self):
        self.assertEqual([s.value for s in StatusItem],
                         ["Recebido", "Em afiação", "Pronto", "Entregue", "Cancelado"])

    def test_fluxo_proximo_e_anterior(self):
        self.assertIs(StatusItem.RECEBIDO.proximo, StatusItem.EM_AFIACAO)
        self.assertIs(StatusItem.PRONTO.proximo, StatusItem.ENTREGUE)
        self.assertIsNone(StatusItem.ENTREGUE.proximo)
        self.assertIs(StatusItem.PRONTO.anterior, StatusItem.EM_AFIACAO)
        self.assertIsNone(StatusItem.RECEBIDO.anterior)

    def test_transicoes_permitidas(self):
        self.assertTrue(StatusItem.RECEBIDO.pode_ir_para(StatusItem.EM_AFIACAO))
        self.assertTrue(StatusItem.EM_AFIACAO.pode_ir_para(StatusItem.CANCELADO))
        self.assertFalse(StatusItem.RECEBIDO.pode_ir_para(StatusItem.PRONTO))
        self.assertFalse(StatusItem.PRONTO.pode_ir_para(StatusItem.EM_AFIACAO))
        self.assertFalse(StatusItem.ENTREGUE.pode_ir_para(StatusItem.CANCELADO))
        self.assertFalse(StatusItem.CANCELADO.pode_ir_para(StatusItem.RECEBIDO))

    def test_tipos_e_canais(self):
        self.assertIs(TipoMovimentacao.de_texto("devolução"), TipoMovimentacao.DEVOLUCAO)
        self.assertIs(TipoMovimentacao.de_texto("Devolucao"), TipoMovimentacao.DEVOLUCAO)
        self.assertIs(CanalComunicacao.de_texto("whatsapp"), CanalComunicacao.WHATSAPP)
        self.assertIs(Perfil.de_texto("administrador"), Perfil.ADMINISTRADOR)
        for funcao, valor in ((TipoMovimentacao.de_texto, "x"), (CanalComunicacao.de_texto, "x"), (Perfil.de_texto, "x")):
            with self.assertRaises(ValidacaoError):
                funcao(valor)


class TestUtil(unittest.TestCase):
    def test_para_dinheiro(self):
        self.assertEqual(para_dinheiro(15), Decimal("15.00"))
        self.assertEqual(para_dinheiro("15,5"), Decimal("15.50"))
        self.assertEqual(para_dinheiro("R$ 1.234,56"), Decimal("1234.56"))
        self.assertEqual(para_dinheiro(0.1 + 0.2), Decimal("0.30"))

    def test_para_dinheiro_invalido(self):
        for entrada in ("abc", None, True, "", float("nan")):
            with self.assertRaises(ValidacaoError):
                para_dinheiro(entrada)

    def test_formatar_dinheiro(self):
        self.assertEqual(formatar_dinheiro(Decimal("1234.5")), "R$ 1.234,50")
        self.assertEqual(formatar_dinheiro(0), "R$ 0,00")


class TestCliente(unittest.TestCase):
    def test_criacao_e_formatacao_do_telefone(self):
        c = Cliente("  Maria   Souza ", "11987654321", "prefere fio fino")
        self.assertEqual(c.nome, "Maria Souza")
        self.assertEqual(c.telefone, "(11) 98765-4321")
        self.assertEqual(c.telefone_numeros, "11987654321")
        self.assertEqual(Cliente("Fixo", "1133334444").telefone, "(11) 3333-4444")
        self.assertEqual(Cliente("Com 55", "+55 11 98765-4321").telefone, "(11) 98765-4321")

    def test_nome_obrigatorio(self):
        for nome in ("", "   ", None):
            with self.assertRaises(ValidacaoError):
                Cliente(nome, "(11) 98765-4321")

    def test_telefone_invalido(self):
        for telefone in ("123", "", "(11) 88765-4321", "abcdefghijk"):
            with self.assertRaises(ValidacaoError):
                Cliente("Maria", telefone)

    def test_alterar_telefone_valida_de_novo(self):
        c = criar_cliente()
        c.telefone = "(11) 97777-6666"
        self.assertEqual(c.telefone, "(11) 97777-6666")
        with self.assertRaises(ValidacaoError):
            c.telefone = "1"

    def test_id_so_pode_ser_atribuido_uma_vez(self):
        c = criar_cliente()
        c.atribuir_id(1)
        with self.assertRaises(ValidacaoError):
            c.atribuir_id(2)

    def test_metodos_especiais(self):
        c = criar_cliente()
        self.assertEqual(str(c), "Maria Souza - (11) 98765-4321")
        self.assertIn("Maria Souza", repr(c))
        self.assertTrue(c)  # cliente sem pedidos continua "verdadeiro"
        criar_pedido(c)
        self.assertEqual(len(c.pedidos), 1)

    def test_igualdade_por_id(self):
        a, b, c = criar_cliente(), criar_cliente(), criar_cliente()
        a.atribuir_id(1)
        b.atribuir_id(1)
        c.atribuir_id(2)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertEqual(len({a, b, c}), 2)
        self.assertNotEqual(a, "Maria")

    def test_historico_por_situacao(self):
        c = criar_cliente()
        ativo, entregue, cancelado = criar_pedido(c), criar_pedido(c), criar_pedido(c)
        entregue.avancar("Em afiação")
        entregue.avancar("Pronto")
        entregue.confirmar_entrega("Cliente")
        cancelado.cancelar("desistiu")
        self.assertEqual(c.pedidos_ativos(), [ativo])
        self.assertEqual(c.pedidos_entregues(), [entregue])
        self.assertEqual(c.pedidos_cancelados(), [cancelado])
        self.assertTrue(c.possui_pedidos())


class TestItem(unittest.TestCase):
    def test_criacao(self):
        i = Item("Alicate", "Mundial 777", "15,00", observacao_estado="mola frouxa")
        self.assertEqual(i.valor, Decimal("15.00"))
        self.assertIs(i.status, StatusItem.RECEBIDO)  # RN04
        self.assertEqual(i.observacao_estado, "mola frouxa")

    def test_descricao_e_tipo_obrigatorios(self):  # RN03
        with self.assertRaises(ValidacaoError):
            Item("Alicate", "", 10)
        with self.assertRaises(ValidacaoError):
            Item("", "Mundial", 10)

    def test_valor_negativo_ou_invalido(self):
        with self.assertRaises(ValidacaoError):
            Item("Alicate", "X", -1)
        with self.assertRaises(ValidacaoError):
            Item("Alicate", "X", "dez")

    def test_valor_zero_e_aceito(self):
        self.assertEqual(Item("Alicate", "X", 0).valor, Decimal("0.00"))

    def test_fluxo_de_status(self):
        i = Item("Alicate", "X", 10)
        i.mudar_status("Em afiação")
        i.mudar_status(StatusItem.PRONTO)
        i.mudar_status("Entregue")
        self.assertIs(i.status, StatusItem.ENTREGUE)

    def test_nao_pula_etapa_nem_volta(self):
        i = Item("Alicate", "X", 10)
        with self.assertRaises(TransicaoInvalidaError):
            i.mudar_status("Pronto")
        i.mudar_status("Em afiação")
        with self.assertRaises(TransicaoInvalidaError):
            i.mudar_status("Recebido")

    def test_item_entregue_ou_cancelado_nao_muda(self):
        i = Item("Alicate", "X", 10)
        i.mudar_status("Cancelado")
        with self.assertRaises(TransicaoInvalidaError):
            i.mudar_status("Em afiação")

    def test_status_nao_tem_setter(self):
        i = Item("Alicate", "X", 10)
        with self.assertRaises(AttributeError):
            i.status = StatusItem.PRONTO

    def test_str(self):
        self.assertEqual(str(Item("Alicate", "Mundial", 15)), "Alicate - Mundial (R$ 15,00) [Recebido]")


class TestPedido(unittest.TestCase):
    def test_pedido_exige_cliente(self):  # RN01
        with self.assertRaises(ValidacaoError):
            Pedido(None, [Item("A", "B", 1)])
        with self.assertRaises(ValidacaoError):
            Pedido("Maria", [Item("A", "B", 1)])

    def test_pedido_exige_item(self):  # RN02
        with self.assertRaises(ValidacaoError):
            Pedido(criar_cliente(), [])

    def test_itens_recebem_codigos_sequenciais(self):
        p = criar_pedido()
        self.assertEqual([i.id for i in p.itens], [1, 2])

    def test_itens_mantem_descricao_propria(self):  # CA03
        p = criar_pedido()
        self.assertEqual([i.descricao for i in p.itens], ["Mundial 777", "Ponta curva"])

    def test_pedido_novo_comeca_recebido(self):
        self.assertIs(criar_pedido().status, StatusItem.RECEBIDO)

    def test_pedido_se_registra_no_cliente(self):
        c = criar_cliente()
        p = criar_pedido(c)
        self.assertEqual(p.cliente, c)
        self.assertIn(p, c.pedidos)

    def test_valores(self):
        p = criar_pedido()
        self.assertEqual(p.valor_total, Decimal("35.00"))
        p.mudar_status_item(1, "Cancelado")
        self.assertEqual(p.valor_total, Decimal("35.00"))
        self.assertEqual(p.valor_a_cobrar, Decimal("20.00"))

    def test_remover_ultimo_item_e_bloqueado(self):  # RN02
        p = criar_pedido()
        p.remover_item(1)
        with self.assertRaises(RegraDeNegocioError):
            p.remover_item(2)
        self.assertEqual(len(p), 1)

    def test_adicionar_item(self):
        p = criar_pedido()
        item = p.adicionar_item(Item("Tesoura", "Nova", 30))
        self.assertEqual(item.id, 3)
        self.assertEqual(len(p), 3)
        with self.assertRaises(ValidacaoError):
            p.adicionar_item("não é item")

    def test_item_inexistente(self):
        with self.assertRaises(ValidacaoError):
            criar_pedido().obter_item(99)

    def test_status_geral_acompanha_os_itens(self):
        p = criar_pedido()
        p.mudar_status_item(1, "Em afiação")
        self.assertIs(p.status, StatusItem.EM_AFIACAO)
        p.mudar_status_item(1, "Pronto")
        self.assertIs(p.status, StatusItem.EM_AFIACAO)
        p.mudar_status_item(2, "Em afiação")
        p.mudar_status_item(2, "Pronto")
        self.assertIs(p.status, StatusItem.PRONTO)

    def test_status_ignora_item_cancelado(self):
        p = criar_pedido()
        p.mudar_status_item(1, "Cancelado")
        p.avancar("Em afiação")
        p.avancar("Pronto")
        self.assertIs(p.status, StatusItem.PRONTO)

    def test_avancar_leva_itens_da_etapa_anterior(self):
        p = criar_pedido()
        alterados = p.avancar("Em afiação")
        self.assertEqual(len(alterados), 2)
        with self.assertRaises(TransicaoInvalidaError):
            p.avancar("Em afiação")  # ninguém está em "Recebido"

    def test_avancar_nao_entrega_nem_cancela(self):
        p = criar_pedido()
        with self.assertRaises(RegraDeNegocioError):
            p.avancar("Entregue")
        with self.assertRaises(TransicaoInvalidaError):
            p.avancar("Cancelado")
        with self.assertRaises(TransicaoInvalidaError):
            p.avancar("Recebido")

    def test_item_nao_pode_ser_entregue_sem_confirmacao(self):  # RN10
        p = criar_pedido()
        with self.assertRaises(RegraDeNegocioError):
            p.mudar_status_item(1, "Entregue")

    def test_confirmar_entrega(self):
        p = criar_pedido()
        p.avancar("Em afiação")
        p.avancar("Pronto")
        p.confirmar_entrega("Própria cliente", date(2026, 11, 21))
        self.assertIs(p.status, StatusItem.ENTREGUE)
        self.assertEqual(p.data_entrega, date(2026, 11, 21))
        self.assertEqual(p.entrega_confirmada_por, "Própria cliente")

    def test_entrega_exige_pedido_pronto_e_confirmacao(self):  # RN10
        p = criar_pedido()
        with self.assertRaises(TransicaoInvalidaError):
            p.confirmar_entrega("Cliente")
        p.avancar("Em afiação")
        p.avancar("Pronto")
        with self.assertRaises(ValidacaoError):
            p.confirmar_entrega("  ")
        self.assertIs(p.status, StatusItem.PRONTO)

    def test_cancelar_preserva_pedido_e_itens(self):  # RN12
        c = criar_cliente()
        p = criar_pedido(c)
        p.cancelar("Cliente desistiu")
        self.assertIs(p.status, StatusItem.CANCELADO)
        self.assertEqual(p.motivo_cancelamento, "Cliente desistiu")
        self.assertEqual(len(p), 2)
        self.assertIn(p, c.pedidos_cancelados())

    def test_cancelar_sem_motivo_usa_nao_informado(self):  # RF12
        p = criar_pedido()
        p.cancelar("   ")
        self.assertEqual(p.motivo_cancelamento, "não informado")

    def test_cancelar_duas_vezes_ou_apos_entrega(self):
        p = criar_pedido()
        p.cancelar("x")
        with self.assertRaises(RegraDeNegocioError):
            p.cancelar("x")
        q = criar_pedido()
        q.avancar("Em afiação")
        q.avancar("Pronto")
        q.confirmar_entrega("Cliente")
        with self.assertRaises(RegraDeNegocioError):
            q.cancelar("x")

    def test_comunicacao_so_com_pedido_pronto(self):  # RN06
        p = criar_pedido()
        com = Comunicacao(datetime(2026, 11, 20, 9, 30), "WhatsApp", "Joao")
        with self.assertRaises(RegraDeNegocioError):
            p.registrar_comunicacao(com)
        p.avancar("Em afiação")
        p.avancar("Pronto")
        self.assertFalse(p.comunicado)
        p.registrar_comunicacao(com)
        self.assertTrue(p.comunicado)
        self.assertEqual(p.comunicacoes[0].canal, CanalComunicacao.WHATSAPP)
        with self.assertRaises(ValidacaoError):
            p.registrar_comunicacao("whatsapp")

    def test_comunicacao_valida_canal_e_responsavel(self):
        with self.assertRaises(ValidacaoError):
            Comunicacao(datetime.now(), "Pombo-correio", "Joao")
        with self.assertRaises(ValidacaoError):
            Comunicacao(datetime.now(), "WhatsApp", "")

    def test_previsao(self):
        p = criar_pedido(data_abertura=date(2026, 11, 20))
        p.previsao = "2026-11-25"
        self.assertEqual(p.previsao, datetime(2026, 11, 25))
        p.previsao = datetime(2026, 11, 25, 17, 30)
        self.assertEqual(p.previsao.hour, 17)
        p.previsao = None
        self.assertIsNone(p.previsao)
        with self.assertRaises(ValidacaoError):
            p.previsao = "2026-11-19"
        with self.assertRaises(ValidacaoError):
            p.previsao = "amanhã"

    def test_editar_registra_autor_data_e_resumo(self):  # RN11
        p = criar_pedido(data_abertura=date(2026, 11, 20))
        quando = datetime(2026, 11, 21, 8, 0)
        mudancas = p.editar("Dona Ana", previsao="2026-11-28", observacoes="Urgente",
                            itens={1: {"valor": "17,00"}}, quando=quando)
        self.assertEqual(len(mudancas), 3)
        self.assertEqual(p.observacoes, "Urgente")
        self.assertEqual(p.obter_item(1).valor, Decimal("17.00"))
        registro = p.historico[0]
        self.assertEqual((registro.usuario, registro.data), ("Dona Ana", quando))
        self.assertIn("R$ 15,00 -> R$ 17,00", registro.resumo)
        self.assertEqual(len(p), 2)  # o pedido continua existindo

    def test_editar_sem_mudanca_e_erro(self):
        p = criar_pedido()
        with self.assertRaises(ValidacaoError):
            p.editar("Dona Ana", observacoes="")
        with self.assertRaises(ValidacaoError):
            p.editar("Dona Ana", itens={1: {"descricao": "Mundial 777"}})
        self.assertEqual(p.historico, ())

    def test_editar_campo_nao_permitido(self):
        with self.assertRaises(ValidacaoError):
            criar_pedido().editar("Dona Ana", itens={1: {"status": "Pronto"}})

    def test_pedido_entregue_ou_cancelado_nao_e_editavel(self):
        p = criar_pedido()
        p.cancelar("x")
        with self.assertRaises(RegraDeNegocioError):
            p.editar("Dona Ana", observacoes="novo")
        with self.assertRaises(RegraDeNegocioError):
            p.adicionar_item(Item("A", "B", 1))

    def test_adicionar_e_remover_item_registram_historico(self):
        p = criar_pedido()
        p.adicionar_item(Item("Tesoura", "Nova", 30), "Dona Ana")
        p.remover_item(3, "Dona Ana")
        self.assertEqual(len(p.historico), 2)

    def test_metodos_especiais(self):
        p = criar_pedido()
        p.atribuir_id(101)
        self.assertEqual(len(p), 2)
        self.assertEqual([i.id for i in p], [1, 2])
        self.assertEqual(str(p), "Pedido #101 - Maria Souza - Recebido - 2 item(ns) - R$ 35,00")
        self.assertIn("id=101", repr(p))
        outro = criar_pedido()
        outro.atribuir_id(101)
        self.assertEqual(p, outro)
        with self.assertRaises(ValidacaoError):
            p.atribuir_id(5)


class TestUsuario(unittest.TestCase):
    def test_usuario_e_abstrata(self):
        with self.assertRaises(TypeError):
            Usuario("Ana", "ana", "senha123")

    def test_fabrica_devolve_a_classe_do_perfil(self):
        self.assertIsInstance(Usuario.criar("administrador", "Ana", "ana", "senha123"), Administrador)
        self.assertIsInstance(Usuario.criar(Perfil.COLABORADOR, "Joao", "joao", "senha123"), Colaborador)

    def test_administrador_tem_acesso_total(self):
        admin = Usuario.criar("Administrador", "Ana", "ana", "senha123")
        for acao in Acao:
            self.assertTrue(admin.pode(acao))

    def test_colaborador_so_consulta_cadastra_cliente_e_comunica(self):
        colab = Usuario.criar("Colaborador", "Joao", "joao", "senha123")
        permitidas = {Acao.CONSULTAR, Acao.CADASTRAR_CLIENTE, Acao.REGISTRAR_COMUNICACAO}
        for acao in Acao:
            self.assertEqual(colab.pode(acao), acao in permitidas, acao)

    def test_exigir_lanca_erro_de_permissao(self):  # RN09
        colab = Usuario.criar("Colaborador", "Joao", "joao", "senha123")
        colab.exigir(Acao.CONSULTAR)
        with self.assertRaises(PermissaoNegadaError):
            colab.exigir(Acao.ALTERAR_STATUS)

    def test_usuario_inativo_perde_acesso(self):
        admin = Usuario.criar("Administrador", "Ana", "ana", "senha123")
        admin.desativar()
        self.assertFalse(admin.pode(Acao.CONSULTAR))
        with self.assertRaises(PermissaoNegadaError):
            admin.exigir(Acao.CONSULTAR)
        admin.ativar()
        self.assertTrue(admin.pode(Acao.CONSULTAR))

    def test_senha_nao_fica_em_texto_puro(self):  # RNF03
        u = Usuario.criar("Colaborador", "Joao", "joao", "senha123")
        self.assertNotIn("senha123", u.senha_hash)
        self.assertNotEqual(u.senha_hash, "senha123")
        self.assertTrue(u.verificar_senha("senha123"))
        self.assertFalse(u.verificar_senha("outra-senha"))
        self.assertFalse(u.verificar_senha(None))

    def test_mesma_senha_gera_hashes_diferentes(self):
        a = Usuario.criar("Colaborador", "Joao", "joao", "senha123")
        b = Usuario.criar("Colaborador", "Maria", "maria", "senha123")
        self.assertNotEqual(a.senha_hash, b.senha_hash)

    def test_senha_curta_e_login_invalido(self):
        with self.assertRaises(ValidacaoError):
            Usuario.criar("Colaborador", "Joao", "joao", "123")
        for login in ("jo", "João Lima", "", "a" * 31):
            with self.assertRaises(ValidacaoError):
                Usuario.criar("Colaborador", "Joao", login, "senha123")

    def test_recria_com_hash_guardado(self):
        u = Usuario.criar("Colaborador", "Joao", "joao", "senha123")
        copia = Colaborador("Joao", "joao", senha_hash=u.senha_hash, salt=u.salt)
        self.assertTrue(copia.verificar_senha("senha123"))
        with self.assertRaises(ValidacaoError):
            Colaborador("Joao", "joao")

    def test_trocar_senha(self):
        u = Usuario.criar("Colaborador", "Joao", "joao", "senha123")
        u.definir_senha("novasenha")
        self.assertTrue(u.verificar_senha("novasenha"))
        self.assertFalse(u.verificar_senha("senha123"))

    def test_metodos_especiais(self):
        u = Usuario.criar("Colaborador", "Joao Lima", "JOAO", "senha123")
        self.assertEqual(u.login, "joao")
        self.assertEqual(str(u), "Joao Lima (Colaborador)")
        self.assertIn("login='joao'", repr(u))
        self.assertEqual(u, Usuario.criar("Administrador", "Outro", "joao", "abcdef"))
        self.assertEqual(len({u, Usuario.criar("Colaborador", "X", "joao", "abcdef")}), 1)


class TestMovimentacao(unittest.TestCase):
    def test_movimentacao_e_abstrata(self):
        with self.assertRaises(TypeError):
            Movimentacao(10, "x")

    def test_efeito_no_caixa_varia_por_tipo(self):  # polimorfismo
        self.assertEqual(Recebimento(50, "pagamento").efeito_no_caixa(), Decimal("50.00"))
        self.assertEqual(Gasto(30, "lixas").efeito_no_caixa(), Decimal("-30.00"))
        self.assertEqual(Devolucao(15, "sinal").efeito_no_caixa(), Decimal("-15.00"))

    def test_cada_classe_tem_seu_tipo(self):  # RN07
        self.assertEqual({Recebimento.tipo, Gasto.tipo, Devolucao.tipo}, set(TipoMovimentacao))

    def test_fabrica(self):
        self.assertIsInstance(Movimentacao.criar("Gasto", 10, "x"), Gasto)
        self.assertIsInstance(Movimentacao.criar("devolução", 10, "x"), Devolucao)
        self.assertIsInstance(Movimentacao.criar(TipoMovimentacao.RECEBIMENTO, 10, "x"), Recebimento)

    def test_valor_deve_ser_positivo(self):  # RF08
        for valor in (0, -5, "abc"):
            with self.assertRaises(ValidacaoError):
                Recebimento(valor, "x")

    def test_descricao_obrigatoria(self):
        with self.assertRaises(ValidacaoError):
            Gasto(10, "  ")

    def test_data_e_forma_de_pagamento(self):
        m = Recebimento(10, "x", "2026-11-20", " Pix ")
        self.assertEqual(m.data, date(2026, 11, 20))
        self.assertEqual(m.forma_pagamento, "Pix")
        self.assertEqual(Recebimento(10, "x").data, date.today())

    def test_vinculo_opcional_com_pedido(self):
        p = criar_pedido()
        self.assertIs(Recebimento(10, "x", pedido=p).pedido, p)
        self.assertIsNone(Gasto(10, "x").pedido)

    def test_metodos_especiais(self):
        m = Recebimento(45, "Adiantamento", "2026-10-12")
        self.assertEqual(str(m), "12/10/2026 - Recebimento - Adiantamento - R$ 45,00")
        self.assertIn("Recebimento(", repr(m))
        m.atribuir_id(1)
        outra = Gasto(1, "x")
        outra.atribuir_id(1)
        self.assertEqual(m, outra)


if __name__ == "__main__":
    unittest.main()
