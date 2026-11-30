import unittest
from datetime import date, datetime
from decimal import Decimal

from afiafacil.exceptions import (AutenticacaoError, ClienteDuplicadoError, NaoEncontradoError,
                                  PermissaoNegadaError, RegraDeNegocioError, TransicaoInvalidaError,
                                  ValidacaoError)
from afiafacil.models import Devolucao, Perfil, Recebimento, StatusItem, TipoMovimentacao

from ._apoio import criar_sistema

ITENS = [{"tipo": "Alicate de Cutícula", "descricao": "Mundial 777", "valor": "15,00"},
         {"tipo": "Tesoura", "descricao": "Ponta curva", "valor": "20,00"}]


class BaseServicos(unittest.TestCase):
    def setUp(self):
        self.s, self.admin, self.colab, self.relogio = criar_sistema()
        self.cliente = self.s.clientes.cadastrar(self.admin, "Maria Souza", "(11) 98765-4321")

    def novo_pedido(self, itens=None):
        return self.s.pedidos.criar(self.admin, self.cliente.id, itens or ITENS, "2026-11-25", "teste")

    def deixar_pronto(self, pedido):
        self.s.pedidos.avancar(self.admin, pedido.id, "Em afiação")
        self.s.pedidos.avancar(self.admin, pedido.id, "Pronto")


class TestAutenticacao(BaseServicos):
    def test_login_correto(self):
        self.assertEqual(self.s.autenticacao.entrar("admin", "admin123"), self.admin)
        self.assertEqual(self.s.autenticacao.entrar("ADMIN", "admin123"), self.admin)

    def test_login_ou_senha_errados(self):
        for login, senha in (("admin", "errada"), ("naoexiste", "admin123"), ("", "")):
            with self.assertRaises(AutenticacaoError):
                self.s.autenticacao.entrar(login, senha)

    def test_usuario_inativo_nao_entra(self):
        self.s.usuarios.desativar(self.admin, "joao")
        with self.assertRaises(AutenticacaoError):
            self.s.autenticacao.entrar("joao", "senha123")

    def test_acesso_sem_autenticar_e_bloqueado(self):  # RN08, CA12
        with self.assertRaises(PermissaoNegadaError):
            self.s.clientes.listar(None)
        with self.assertRaises(PermissaoNegadaError):
            self.s.pedidos.listar(None)


class TestUsuarios(BaseServicos):
    def test_admin_cria_colaborador(self):  # RF10
        novo = self.s.usuarios.criar_colaborador(self.admin, "Carla", "carla", "senha123")
        self.assertEqual(novo.perfil, Perfil.COLABORADOR)
        self.assertIsNotNone(novo.id)
        self.assertEqual(len(self.s.usuarios.listar(self.admin)), 3)

    def test_colaborador_nao_gerencia_usuarios(self):
        with self.assertRaises(PermissaoNegadaError):
            self.s.usuarios.criar_colaborador(self.colab, "Carla", "carla", "senha123")
        with self.assertRaises(PermissaoNegadaError):
            self.s.usuarios.listar(self.colab)

    def test_login_repetido(self):
        with self.assertRaises(RegraDeNegocioError):
            self.s.usuarios.criar_colaborador(self.admin, "Outro Joao", "joao", "senha123")

    def test_desativar_e_reativar(self):
        self.s.usuarios.desativar(self.admin, "joao")
        self.assertFalse(self.colab.ativo)
        self.s.usuarios.ativar(self.admin, "joao")
        self.assertTrue(self.colab.ativo)

    def test_nao_desativa_a_propria_conta_nem_usuario_inexistente(self):
        with self.assertRaises(RegraDeNegocioError):
            self.s.usuarios.desativar(self.admin, "admin")
        with self.assertRaises(NaoEncontradoError):
            self.s.usuarios.desativar(self.admin, "fantasma")


class TestPermissoes(BaseServicos):
    def test_colaborador_nao_altera_status(self):  # RN09, CA05
        pedido = self.novo_pedido()
        with self.assertRaises(PermissaoNegadaError):
            self.s.pedidos.avancar(self.colab, pedido.id, "Em afiação")
        with self.assertRaises(PermissaoNegadaError):
            self.s.pedidos.mudar_status_item(self.colab, pedido.id, 1, "Em afiação")
        self.assertIs(pedido.status, StatusItem.RECEBIDO)

    def test_colaborador_nao_cancela_edita_nem_entrega(self):
        pedido = self.novo_pedido()
        self.deixar_pronto(pedido)
        with self.assertRaises(PermissaoNegadaError):
            self.s.pedidos.cancelar(self.colab, pedido.id, "x")
        with self.assertRaises(PermissaoNegadaError):
            self.s.pedidos.editar(self.colab, pedido.id, observacoes="x")
        with self.assertRaises(PermissaoNegadaError):
            self.s.pedidos.confirmar_entrega(self.colab, pedido.id, "Cliente")

    def test_colaborador_nao_registra_comunicacao(self):
        pedido = self.novo_pedido()
        self.deixar_pronto(pedido)
        with self.assertRaises(PermissaoNegadaError):
            self.s.pedidos.registrar_comunicacao(self.colab, pedido.id, "WhatsApp")

    def test_colaborador_nao_acessa_financeiro(self):
        with self.assertRaises(PermissaoNegadaError):
            self.s.financeiro.lancar(self.colab, "Gasto", 10, "x")
        with self.assertRaises(PermissaoNegadaError):
            self.s.financeiro.resumo(self.colab)

    def test_tentativa_negada_fica_registrada(self):  # RF10
        pedido = self.novo_pedido()
        self.assertEqual(self.s.banco.tentativas_negadas, [])
        with self.assertRaises(PermissaoNegadaError):
            self.s.pedidos.avancar(self.colab, pedido.id, "Em afiação")
        tentativa = self.s.banco.tentativas_negadas[0]
        self.assertEqual((tentativa.login, tentativa.acao, tentativa.data),
                         ("joao", "alterar status", self.relogio.agora))

    def test_colaborador_pode_criar_pedido_vinculado_a_cliente(self):
        pedido = self.s.pedidos.criar(self.colab, self.cliente.id, ITENS, "2026-11-30", "pedido do colaborador")
        self.assertIsNotNone(pedido.id)
        self.assertIs(pedido.cliente, self.cliente)
        self.assertEqual(len(pedido.itens), 2)
        self.assertEqual(self.s.banco.tentativas_negadas, [])

    def test_colaborador_consulta_e_cadastra_cliente(self):
        pedido = self.novo_pedido()
        self.deixar_pronto(pedido)
        self.assertEqual(len(self.s.pedidos.listar(self.colab)), 1)
        self.assertIsNotNone(self.s.clientes.cadastrar(self.colab, "Joana", "(11) 99123-4567"))
        self.assertEqual(self.s.banco.tentativas_negadas, [])

    def test_edicao_de_pedidos_encerrados_e_bloqueada(self):
        pedido = self.novo_pedido()
        self.deixar_pronto(pedido)
        self.s.pedidos.confirmar_entrega(self.admin, pedido.id, "Cliente")
        with self.assertRaises(RegraDeNegocioError):
            self.s.pedidos.editar(self.admin, pedido.id, observacoes="tentativa em entregue")
        with self.assertRaises(PermissaoNegadaError):
            self.s.pedidos.editar(self.colab, pedido.id, observacoes="tentativa colab")

    def test_usuario_inativo_nao_usa_o_sistema(self):
        self.s.usuarios.desativar(self.admin, "joao")
        with self.assertRaises(PermissaoNegadaError):
            self.s.clientes.listar(self.colab)


class TestClientes(BaseServicos):
    def test_cadastro_persiste_e_recebe_id(self):  # RF01, CA01
        self.assertEqual(self.cliente.id, 1)
        self.assertEqual(self.s.clientes.obter(self.admin, 1), self.cliente)

    def test_cadastro_exige_nome_e_contato_validos(self):
        with self.assertRaises(ValidacaoError):
            self.s.clientes.cadastrar(self.admin, "", "(11) 98765-4321")
        with self.assertRaises(ValidacaoError):
            self.s.clientes.cadastrar(self.admin, "Joana", "123")

    def test_duplicidade_gera_aviso(self):  # RF01
        with self.assertRaises(ClienteDuplicadoError) as ctx:
            self.s.clientes.cadastrar(self.admin, "Outra Pessoa", "11 98765-4321")
        self.assertEqual(ctx.exception.existentes, (self.cliente,))
        with self.assertRaises(ClienteDuplicadoError):
            self.s.clientes.cadastrar(self.admin, "maria souza", "(11) 91111-2222")

    def test_duplicidade_confirmada_cadastra(self):
        outro = self.s.clientes.cadastrar(self.admin, "Maria Souza", "(11) 91111-2222", confirmar_duplicidade=True)
        self.assertEqual(outro.id, 2)

    def test_buscar_por_nome_e_telefone(self):
        self.s.clientes.cadastrar(self.admin, "Carlos Barbearia", "(11) 97654-3210")
        self.assertEqual([c.nome for c in self.s.clientes.buscar(self.admin, "maria")], ["Maria Souza"])
        self.assertEqual([c.nome for c in self.s.clientes.buscar(self.admin, "97654")], ["Carlos Barbearia"])
        self.assertEqual([c.nome for c in self.s.clientes.buscar(self.admin, "(11) 97654")], ["Carlos Barbearia"])
        self.assertEqual(self.s.clientes.buscar(self.admin, "Maria 7654"), [])  # texto misto não vira busca por telefone
        self.assertEqual(self.s.clientes.buscar(self.admin, "zzz"), [])
        self.assertEqual(len(self.s.clientes.buscar(self.admin, "")), 2)

    def test_cliente_inexistente(self):
        with self.assertRaises(NaoEncontradoError):
            self.s.clientes.obter(self.admin, 99)

    def test_historico_inclui_cancelados(self):  # RF09, CA06
        ativo, entregue, cancelado = self.novo_pedido(), self.novo_pedido(), self.novo_pedido()
        self.deixar_pronto(entregue)
        self.s.pedidos.confirmar_entrega(self.admin, entregue.id, "Cliente")
        self.s.pedidos.cancelar(self.admin, cancelado.id, "desistiu")
        h = self.s.clientes.historico(self.admin, self.cliente.id)
        self.assertEqual((h.ativos, h.entregues, h.cancelados), ([ativo], [entregue], [cancelado]))

    def test_itens_do_cliente(self):  # RF05
        self.novo_pedido()
        self.novo_pedido([ITENS[0]])
        pares = self.s.clientes.itens_do_cliente(self.admin, self.cliente.id)
        self.assertEqual([(p.id, i.id) for p, i in pares], [(101, 1), (101, 2), (102, 1)])

    def test_excluir_cliente_sem_pedidos(self):
        outro = self.s.clientes.cadastrar(self.admin, "Joana", "(11) 99123-4567")
        self.s.clientes.excluir(self.admin, outro.id)
        with self.assertRaises(NaoEncontradoError):
            self.s.clientes.obter(self.admin, outro.id)

    def test_nao_exclui_cliente_com_pedidos(self):
        self.novo_pedido()
        with self.assertRaises(RegraDeNegocioError):
            self.s.clientes.excluir(self.admin, self.cliente.id)

    def test_colaborador_nao_exclui_cliente(self):
        with self.assertRaises(PermissaoNegadaError):
            self.s.clientes.excluir(self.colab, self.cliente.id)


class TestPedidos(BaseServicos):
    def test_criar_pedido_com_varios_itens(self):  # RF02, CA03
        p = self.novo_pedido()
        self.assertEqual(p.id, 101)
        self.assertEqual(p.data_abertura, date(2026, 11, 20))
        self.assertEqual([i.descricao for i in p.itens], ["Mundial 777", "Ponta curva"])
        self.assertEqual(p.valor_total, Decimal("35.00"))
        self.assertEqual(self.s.pedidos.criar(self.admin, self.cliente.id, ITENS).id, 102)

    def test_pedido_sem_item_ou_cliente_e_bloqueado(self):  # CA02
        with self.assertRaises(ValidacaoError):
            self.s.pedidos.criar(self.admin, self.cliente.id, [])
        with self.assertRaises(NaoEncontradoError):
            self.s.pedidos.criar(self.admin, 99, ITENS)
        self.assertEqual(self.s.banco.pedidos.listar(), [])

    def test_item_sem_descricao_bloqueia_o_pedido(self):
        with self.assertRaises(ValidacaoError):
            self.s.pedidos.criar(self.admin, self.cliente.id, [{"tipo": "Alicate", "descricao": "", "valor": 10}])

    def test_previsao_anterior_a_abertura(self):
        with self.assertRaises(ValidacaoError):
            self.s.pedidos.criar(self.admin, self.cliente.id, ITENS, "2026-11-01")

    def test_fluxo_completo_de_status(self):  # RF04, CA04
        p = self.novo_pedido()
        self.s.pedidos.avancar(self.admin, p.id, "Em afiação")
        self.assertIs(p.status, StatusItem.EM_AFIACAO)
        self.s.pedidos.avancar(self.admin, p.id, "Pronto")
        self.assertIs(p.status, StatusItem.PRONTO)

    def test_status_individual_do_item(self):
        p = self.novo_pedido()
        self.s.pedidos.mudar_status_item(self.admin, p.id, 1, "Em afiação")
        self.assertEqual([i.status for i in p.itens], [StatusItem.EM_AFIACAO, StatusItem.RECEBIDO])
        with self.assertRaises(TransicaoInvalidaError):
            self.s.pedidos.mudar_status_item(self.admin, p.id, 2, "Pronto")

    def test_listar_com_filtros(self):
        a, b = self.novo_pedido(), self.novo_pedido([ITENS[0]])
        self.s.pedidos.avancar(self.admin, b.id, "Em afiação")
        self.assertEqual(self.s.pedidos.listar(self.admin), [b, a])
        self.assertEqual(self.s.pedidos.listar(self.admin, status="Em afiação"), [b])
        self.assertEqual(self.s.pedidos.listar(self.admin, termo="#101"), [a])
        self.assertEqual(self.s.pedidos.listar(self.admin, termo="maria"), [b, a])
        self.assertEqual(self.s.pedidos.listar(self.admin, termo="ponta curva"), [a])

    def test_resumo_por_status(self):
        a = self.novo_pedido()
        self.novo_pedido()
        self.s.pedidos.avancar(self.admin, a.id, "Em afiação")
        r = self.s.pedidos.resumo_por_status(self.admin)
        self.assertEqual((r[StatusItem.RECEBIDO], r[StatusItem.EM_AFIACAO], r[StatusItem.PRONTO]), (1, 1, 0))

    def test_comunicacao_guarda_data_canal_e_responsavel(self):  # RF07, CA07
        p = self.novo_pedido()
        with self.assertRaises(RegraDeNegocioError):
            self.s.pedidos.registrar_comunicacao(self.admin, p.id, "WhatsApp")
        self.deixar_pronto(p)
        self.s.pedidos.registrar_comunicacao(self.admin, p.id, "whatsapp", "avisado pela manhã")
        c = p.comunicacoes[0]
        self.assertEqual((c.data, c.canal.value, c.responsavel), (self.relogio.agora, "WhatsApp", "Dona Ana"))

    def test_entrega_exige_confirmacao_e_lanca_recebimento(self):  # RN10
        p = self.novo_pedido()
        self.deixar_pronto(p)
        with self.assertRaises(ValidacaoError):
            self.s.pedidos.confirmar_entrega(self.admin, p.id, "")
        pedido, recebimento = self.s.pedidos.confirmar_entrega(self.admin, p.id, "Cliente", "Pix")
        self.assertIs(pedido.status, StatusItem.ENTREGUE)
        self.assertIsInstance(recebimento, Recebimento)
        self.assertEqual((recebimento.valor, recebimento.pedido, recebimento.forma_pagamento),
                         (Decimal("35.00"), p, "Pix"))

    def test_entrega_nao_cobra_duas_vezes(self):
        p = self.novo_pedido()
        self.s.financeiro.lancar(self.admin, "Recebimento", 35, "pago antes", pedido_id=p.id)
        self.deixar_pronto(p)
        _, recebimento = self.s.pedidos.confirmar_entrega(self.admin, p.id, "Cliente")
        self.assertIsNone(recebimento)
        self.assertEqual(len(self.s.banco.movimentacoes), 1)

    def test_entrega_cobra_so_o_que_falta(self):
        p = self.novo_pedido()
        self.s.financeiro.lancar(self.admin, "Recebimento", 10, "sinal", pedido_id=p.id)
        self.deixar_pronto(p)
        _, recebimento = self.s.pedidos.confirmar_entrega(self.admin, p.id, "Cliente")
        self.assertEqual(recebimento.valor, Decimal("25.00"))

    def test_entrega_sem_lancar_pagamento(self):
        p = self.novo_pedido()
        self.deixar_pronto(p)
        _, recebimento = self.s.pedidos.confirmar_entrega(self.admin, p.id, "Cliente", registrar_pagamento=False)
        self.assertIsNone(recebimento)

    def test_nao_entrega_pedido_que_nao_esta_pronto(self):
        p = self.novo_pedido()
        with self.assertRaises(TransicaoInvalidaError):
            self.s.pedidos.confirmar_entrega(self.admin, p.id, "Cliente")

    def test_editar_pedido_preserva_o_registro(self):  # RF11, CA09
        p = self.novo_pedido()
        self.s.pedidos.editar(self.admin, p.id, observacoes="Cuidado com a mola", itens={2: {"valor": "22,50"}})
        atualizado = self.s.banco.pedidos.obter(p.id)
        self.assertEqual(atualizado.observacoes, "Cuidado com a mola")
        self.assertEqual(atualizado.obter_item(2).valor, Decimal("22.50"))
        registro = atualizado.historico[0]
        self.assertEqual((registro.usuario, registro.data), ("Dona Ana", self.relogio.agora))

    def test_adicionar_e_remover_item_pelo_servico(self):
        p = self.novo_pedido()
        novo = self.s.pedidos.adicionar_item(self.admin, p.id, "Alicate", "Novo", "12,00")
        self.assertEqual(len(p), 3)
        self.s.pedidos.remover_item(self.admin, p.id, novo.id)
        self.assertEqual(len(p), 2)
        self.assertEqual(len(p.historico), 2)

    def test_cancelar_mantem_historico_e_nao_apaga_pagamento(self):  # RF12, CA10
        p = self.novo_pedido()
        self.s.financeiro.lancar(self.admin, "Recebimento", 15, "sinal", pedido_id=p.id)
        self.s.pedidos.cancelar(self.admin, p.id, "Cliente desistiu")
        self.assertIs(p.status, StatusItem.CANCELADO)
        self.assertEqual(p.motivo_cancelamento, "Cliente desistiu")
        self.assertEqual(self.s.pedidos.listar(self.admin, status="Cancelado"), [p])
        self.assertEqual(self.s.pedidos.valor_pago(p), Decimal("15.00"))
        devolucao = self.s.financeiro.lancar(self.admin, "Devolução", 15, "devolução do sinal", pedido_id=p.id)
        self.assertIsInstance(devolucao, Devolucao)
        recebimentos = self.s.financeiro.listar(self.admin, tipo="Recebimento")
        self.assertEqual(len(recebimentos), 1)  # o recebimento original continua lá
        self.assertEqual(self.s.pedidos.valor_pago(p), Decimal("0.00"))

    def test_pedido_cancelado_nao_aparece_como_em_andamento(self):
        p = self.novo_pedido()
        self.s.pedidos.cancelar(self.admin, p.id)
        self.assertEqual(self.cliente.pedidos_ativos(), [])
        self.assertEqual(p.motivo_cancelamento, "não informado")

    def test_pedidos_nunca_sao_excluidos(self):  # RN12
        p = self.novo_pedido()
        with self.assertRaises(RegraDeNegocioError):
            self.s.banco.pedidos.remover(p.id)

    def test_pedido_inexistente(self):
        with self.assertRaises(NaoEncontradoError):
            self.s.pedidos.avancar(self.admin, 999, "Em afiação")


class TestFinanceiro(BaseServicos):
    def test_lancamentos_ficam_separados_por_tipo(self):  # RN07, CA08
        f = self.s.financeiro
        f.lancar(self.admin, "Recebimento", 100, "serviço")
        f.lancar(self.admin, "Gasto", 30, "lixas")
        f.lancar(self.admin, "Devolução", 10, "sinal")
        self.assertEqual([m.valor for m in f.listar(self.admin, "Recebimento")], [Decimal("100.00")])
        self.assertEqual([m.valor for m in f.listar(self.admin, TipoMovimentacao.GASTO)], [Decimal("30.00")])
        self.assertEqual(len(f.listar(self.admin)), 3)

    def test_resumo_e_saldo(self):
        f = self.s.financeiro
        f.lancar(self.admin, "Recebimento", 125, "a")
        f.lancar(self.admin, "Gasto", "103,50", "b")
        f.lancar(self.admin, "Devolução", 15, "c")
        r = f.resumo(self.admin)
        self.assertEqual((r.total_recebido, r.total_gasto, r.total_devolvido), (Decimal("125.00"), Decimal("103.50"), Decimal("15.00")))
        self.assertEqual(r.saldo, Decimal("6.50"))

    def test_resumo_por_mes(self):
        f = self.s.financeiro
        f.lancar(self.admin, "Recebimento", 50, "outubro", data="2026-10-10")
        f.lancar(self.admin, "Recebimento", 70, "novembro", data="2026-11-10")
        self.assertEqual(f.resumo(self.admin, 2026, 10).total_recebido, Decimal("50.00"))
        self.assertEqual(f.resumo(self.admin, 2026, 11).total_recebido, Decimal("70.00"))
        self.assertEqual(f.resumo(self.admin).total_recebido, Decimal("120.00"))
        self.assertEqual(f.resumo(self.admin, 2025).total_recebido, Decimal("0.00"))

    def test_valor_positivo_e_obrigatorio(self):  # RF08
        for valor in (0, -1, "x"):
            with self.assertRaises(ValidacaoError):
                self.s.financeiro.lancar(self.admin, "Gasto", valor, "x")
        self.assertEqual(len(self.s.banco.movimentacoes), 0)

    def test_tipo_invalido(self):
        with self.assertRaises(ValidacaoError):
            self.s.financeiro.lancar(self.admin, "Doação", 10, "x")

    def test_vinculo_com_pedido(self):
        p = self.novo_pedido()
        m = self.s.financeiro.lancar(self.admin, "Recebimento", 10, "sinal", pedido_id=p.id)
        self.assertIs(m.pedido, p)
        self.assertEqual(self.s.financeiro.listar(self.admin, pedido_id=p.id), [m])
        with self.assertRaises(NaoEncontradoError):
            self.s.financeiro.lancar(self.admin, "Recebimento", 10, "x", pedido_id=999)

    def test_valor_a_receber_nunca_e_negativo(self):
        p = self.novo_pedido()
        self.s.financeiro.lancar(self.admin, "Recebimento", 100, "pagou a mais", pedido_id=p.id)
        self.assertEqual(self.s.financeiro.valor_a_receber(p), Decimal("0.00"))


if __name__ == "__main__":
    unittest.main()
