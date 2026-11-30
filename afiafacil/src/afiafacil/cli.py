"""Interface de linha de comando do AfiaFácil."""
import argparse
import sys
from datetime import datetime
from pathlib import Path

from .exceptions import AfiaFacilError, ClienteDuplicadoError
from .models import Acao, StatusItem, TipoMovimentacao
from .models._util import formatar_data, formatar_data_hora, formatar_dinheiro, para_dinheiro
from .persistence import carregar_dados_iniciais
from .persistence.carga_inicial import RAIZ_PROJETO
from .services import Sistema


class _Sair(Exception):
    """Fim da entrada de dados (Ctrl+D / arquivo de comandos acabou)."""


class AplicacaoCLI:
    def __init__(self, sistema, entrada=None, saida=print):
        self.sistema = sistema
        # Resolve input no momento da instanciação, facilitando testes e redirecionamentos.
        self._entrada = entrada if entrada is not None else input
        self._saida = saida
        self.usuario = None

    # ----- entrada e saída -----
    def _ler(self, texto):
        try:
            return self._entrada(texto).strip()
        except EOFError:
            raise _Sair() from None

    def _dizer(self, texto=""):
        self._saida(texto)

    def _ler_numero(self, texto):
        valor = self._ler(texto)
        try:
            return int(valor.lstrip("#"))
        except ValueError:
            raise AfiaFacilError("Informe um número válido.") from None

    def _ler_numero_opcional(self, texto):
        valor = self._ler(texto)
        if not valor:
            return None
        try:
            return int(valor.lstrip("#"))
        except ValueError:
            raise AfiaFacilError("Informe um número válido ou deixe em branco.") from None

    def _ler_data_hora(self, texto):
        valor = self._ler(texto)
        if not valor:
            return None
        for formato in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
            try:
                return datetime.strptime(valor, formato)
            except ValueError:
                continue
        raise AfiaFacilError("Data inválida. Use dd/mm/aaaa ou dd/mm/aaaa hh:mm.")

    def _confirmar(self, texto):
        return self._ler(f"{texto} (s/n): ").casefold() in ("s", "sim")

    def _menu(self, titulo, opcoes, voltar="Voltar"):
        """Mostra as opções e executa a escolhida, repetindo até o usuário voltar (0)."""
        while True:
            self._dizer(f"\n=== {titulo} ===")
            for numero, (rotulo, _) in enumerate(opcoes, 1):
                self._dizer(f"{numero}. {rotulo}")
            self._dizer(f"0. {voltar}")
            escolha = self._ler("Opção: ")
            if escolha == "0":
                return
            if not escolha.isdigit() or not 1 <= int(escolha) <= len(opcoes):
                self._dizer("Opção inválida.")
                continue
            try:
                opcoes[int(escolha) - 1][1]()
            except AfiaFacilError as erro:
                self._dizer(f"Erro: {erro}")

    # ----- execução -----
    def executar(self):
        try:
            if not self._entrar():
                return 1
            self._menu_principal()
        except (_Sair, KeyboardInterrupt):
            pass
        self._dizer("\nAté logo!")
        return 0

    def _entrar(self):
        self._dizer("AfiaFácil - Sistema de Gerenciamento de Afiação")
        for _ in range(3):
            login = self._ler("Login: ")
            senha = self._ler("Senha: ")
            try:
                self.usuario = self.sistema.autenticacao.entrar(login, senha)
            except AfiaFacilError as erro:
                self._dizer(f"Erro: {erro}")
                continue
            self._dizer(f"Bem-vindo(a), {self.usuario}.")
            return True
        self._dizer("Número máximo de tentativas atingido.")
        return False

    def _menu_principal(self):
        self._menu("Menu principal", [
            ("Painel", self._painel),
            ("Clientes", self._menu_clientes),
            ("Pedidos", self._menu_pedidos),
            ("Financeiro", self._menu_financeiro),
            ("Usuários", self._menu_usuarios),
        ], voltar="Sair")

    # ----- painel -----
    def _painel(self):
        s = self.sistema
        contagem = s.pedidos.resumo_por_status(self.usuario)
        self._dizer("\nPedidos por status:")
        for status, qtd in contagem.items():
            self._dizer(f"  {status.value}: {qtd}")
        if self.usuario.pode(Acao.CONSULTAR_FINANCEIRO):
            hoje = datetime.now()
            self._dizer(f"\nFinanceiro de {hoje.month:02d}/{hoje.year}:")
            self._mostrar_resumo(s.financeiro.resumo(self.usuario, hoje.year, hoje.month))
            self._dizer("\nFinanceiro geral:")
            self._mostrar_resumo(s.financeiro.resumo(self.usuario))
        self._dizer("\nPedidos recentes:")
        for pedido in s.pedidos.listar(self.usuario)[:5]:
            self._dizer(f"  {pedido}")

    def _mostrar_resumo(self, r):
        self._dizer(f"  Total recebido: {formatar_dinheiro(r.total_recebido)}")
        self._dizer(f"  Gastos: {formatar_dinheiro(r.total_gasto)}")
        self._dizer(f"  Devoluções: {formatar_dinheiro(r.total_devolvido)}")
        self._dizer(f"  Saldo em caixa: {formatar_dinheiro(r.saldo)}")

    # ----- clientes -----
    def _menu_clientes(self):
        self._menu("Clientes", [
            ("Cadastrar cliente", self._cadastrar_cliente),
            ("Buscar / listar clientes", self._buscar_clientes),
            ("Histórico de um cliente", self._historico_cliente),
            ("Itens de um cliente", self._itens_cliente),
            ("Excluir cliente sem pedidos", self._excluir_cliente),
        ])

    def _cadastrar_cliente(self):
        nome = self._ler("Nome: ")
        telefone = self._ler("Telefone/WhatsApp: ")
        obs = self._ler("Observações (opcional): ")
        try:
            cliente = self.sistema.clientes.cadastrar(self.usuario, nome, telefone, obs)
        except ClienteDuplicadoError as aviso:
            self._dizer(f"Aviso: {aviso}")
            if not self._confirmar("Cadastrar mesmo assim?"):
                return
            cliente = self.sistema.clientes.cadastrar(self.usuario, nome, telefone, obs, confirmar_duplicidade=True)
        self._dizer(f"Cliente cadastrado: [{cliente.id}] {cliente}")

    def _buscar_clientes(self):
        for cliente in self.sistema.clientes.buscar(self.usuario, self._ler("Nome ou telefone (vazio lista todos): ")):
            self._dizer(f"[{cliente.id}] {cliente} - {len(cliente.pedidos)} pedido(s)")

    def _historico_cliente(self):
        cliente_id = self._ler_numero("Código do cliente: ")
        h = self.sistema.clientes.historico(self.usuario, cliente_id)
        for titulo, pedidos in (("Ativos", h.ativos), ("Entregues", h.entregues), ("Cancelados", h.cancelados)):
            self._dizer(f"{titulo}:")
            for pedido in pedidos:
                self._dizer(f"  {pedido}")
            if not pedidos:
                self._dizer("  (nenhum)")

    def _itens_cliente(self):
        cliente_id = self._ler_numero("Código do cliente: ")
        for pedido, item in self.sistema.clientes.itens_do_cliente(self.usuario, cliente_id):
            self._dizer(f"  Pedido #{pedido.id}: {item}")

    def _excluir_cliente(self):
        cliente = self.sistema.clientes.excluir(self.usuario, self._ler_numero("Código do cliente: "))
        self._dizer(f"Cliente '{cliente.nome}' excluído.")

    # ----- pedidos -----
    def _menu_pedidos(self):
        self._menu("Pedidos", [
            ("Novo pedido", self._novo_pedido),
            ("Listar pedidos", self._listar_pedidos),
            ("Detalhes de um pedido", self._detalhes_pedido),
            ("Avançar etapa do pedido", self._avancar_pedido),
            ("Alterar status de um item", self._status_item),
            ("Registrar comunicação ao cliente", self._comunicar),
            ("Confirmar entrega", self._entregar),
            ("Editar pedido", self._editar_pedido),
            ("Cancelar pedido", self._cancelar_pedido),
        ])

    def _novo_pedido(self):
        cliente_id = self._ler_numero("Código do cliente: ")
        itens = []
        while True:
            tipo = self._ler(f"Item {len(itens) + 1} - tipo (vazio para terminar): ")
            if not tipo:
                break
            descricao = self._ler("  Descrição: ")
            valor = self._ler("  Valor (R$): ")
            estado = self._ler("  Observação de estado (opcional): ")
            itens.append({"tipo": tipo, "descricao": descricao, "valor": valor, "observacao_estado": estado})
        previsao = self._ler_data_hora("Previsão de conclusão (dd/mm/aaaa [hh:mm], opcional): ")
        obs = self._ler("Observações (opcional): ")
        pedido = self.sistema.pedidos.criar(self.usuario, cliente_id, itens, previsao, obs)
        self._dizer(f"Pedido criado: {pedido}")

    def _listar_pedidos(self):
        filtro = self._ler("Filtrar por status (vazio = todos): ")
        termo = self._ler("Buscar por texto ou número (opcional): ")
        pedidos = self.sistema.pedidos.listar(self.usuario, filtro or None, termo or None)
        for pedido in pedidos:
            previsao = formatar_data_hora(pedido.previsao) if pedido.previsao else "sem previsão"
            self._dizer(f"{pedido} - previsão: {previsao}")
        if not pedidos:
            self._dizer("Nenhum pedido encontrado.")

    def _detalhes_pedido(self):
        pedido = self.sistema.pedidos.obter(self.usuario, self._ler_numero("Número do pedido: "))
        self._dizer(f"\n{pedido}")
        self._dizer(f"Aberto em {formatar_data(pedido.data_abertura)}; previsão: "
                    f"{formatar_data_hora(pedido.previsao) if pedido.previsao else 'não informada'}")
        for item in pedido.itens:
            self._dizer(f"  Item {item.id}: {item}")
        if pedido.observacoes:
            self._dizer(f"Observações: {pedido.observacoes}")
        if pedido.motivo_cancelamento:
            self._dizer(f"Motivo do cancelamento: {pedido.motivo_cancelamento}")
        if pedido.data_entrega:
            self._dizer(f"Entregue em {formatar_data(pedido.data_entrega)} (confirmado por {pedido.entrega_confirmada_por})")
        for c in pedido.comunicacoes:
            self._dizer(f"Comunicação: {c}")
        for h in pedido.historico:
            self._dizer(f"Alteração: {h}")

    def _avancar_pedido(self):
        numero = self._ler_numero("Número do pedido: ")
        novo = self._ler("Nova etapa (Em afiação ou Pronto): ")
        pedido = self.sistema.pedidos.avancar(self.usuario, numero, novo)
        self._dizer(f"{pedido}")

    def _status_item(self):
        numero = self._ler_numero("Número do pedido: ")
        item = self._ler_numero("Código do item: ")
        novo = self._ler("Novo status: ")
        pedido = self.sistema.pedidos.mudar_status_item(self.usuario, numero, item, novo)
        self._dizer(f"{pedido}")

    def _comunicar(self):
        numero = self._ler_numero("Número do pedido: ")
        canal = self._ler("Canal (WhatsApp, Telefone, Presencial ou Outro): ")
        obs = self._ler("Observação (opcional): ")
        comunicacao = self.sistema.pedidos.registrar_comunicacao(self.usuario, numero, canal, obs)
        self._dizer(f"Comunicação registrada: {comunicacao}")

    def _entregar(self):
        numero = self._ler_numero("Número do pedido: ")
        quem = self._ler("Entrega confirmada por (cliente ou entregador): ")
        forma = self._ler("Forma de pagamento (opcional): ")
        pedido, recebimento = self.sistema.pedidos.confirmar_entrega(self.usuario, numero, quem, forma)
        self._dizer(f"Entrega registrada: {pedido}")
        if recebimento:
            self._dizer(f"Recebimento lançado: {recebimento}")

    def _editar_pedido(self):
        numero = self._ler_numero("Número do pedido: ")
        campos = {}
        previsao = self._ler_data_hora("Nova previsão (vazio mantém): ")
        if previsao:
            campos["previsao"] = previsao
        obs = self._ler("Novas observações (vazio mantém): ")
        if obs:
            campos["observacoes"] = obs
        item = self._ler_numero_opcional("Código do item a corrigir (vazio para nenhum): ")
        if item is not None:
            novos = {}
            descricao = self._ler("  Nova descrição (vazio mantém): ")
            valor = self._ler("  Novo valor (vazio mantém): ")
            if descricao:
                novos["descricao"] = descricao
            if valor:
                novos["valor"] = valor
            campos["itens"] = {item: novos}
        pedido = self.sistema.pedidos.editar(self.usuario, numero, **campos)
        self._dizer(f"Pedido atualizado: {pedido}")

    def _cancelar_pedido(self):
        numero = self._ler_numero("Número do pedido: ")
        motivo = self._ler("Motivo do cancelamento (vazio = não informado): ")
        pedido = self.sistema.pedidos.cancelar(self.usuario, numero, motivo)
        self._dizer(f"Pedido cancelado: {pedido} (motivo: {pedido.motivo_cancelamento})")
        pago = self.sistema.pedidos.valor_pago(pedido)
        if pago > 0 and self._confirmar(f"Há {formatar_dinheiro(pago)} pago. Lançar devolução?"):
            mov = self.sistema.financeiro.lancar(
                self.usuario, TipoMovimentacao.DEVOLUCAO, pago,
                f"Devolução - Pedido cancelado #{pedido.id} ({pedido.cliente.nome})", pedido_id=pedido.id)
            self._dizer(f"Devolução lançada: {mov}")

    # ----- financeiro -----
    def _menu_financeiro(self):
        self._menu("Financeiro", [
            ("Resumo geral", lambda: self._mostrar_resumo(self.sistema.financeiro.resumo(self.usuario))),
            ("Listar movimentações", self._listar_movimentacoes),
            ("Nova movimentação", self._nova_movimentacao),
        ])

    def _listar_movimentacoes(self):
        filtro = self._ler("Tipo (Recebimento, Gasto, Devolução; vazio = todos): ")
        lista = self.sistema.financeiro.listar(self.usuario, filtro or None)
        for mov in lista:
            ref = f" (pedido #{mov.pedido.id})" if mov.pedido else ""
            self._dizer(f"[{mov.id}] {mov}{ref}")
        if not lista:
            self._dizer("Nenhuma movimentação encontrada.")

    def _nova_movimentacao(self):
        tipo = self._ler("Tipo (Recebimento, Gasto ou Devolução): ")
        valor = para_dinheiro(self._ler("Valor (R$): "))
        descricao = self._ler("Descrição: ")
        forma = self._ler("Forma de pagamento (opcional): ")
        pedido = self._ler_numero_opcional("Número do pedido (opcional): ")
        mov = self.sistema.financeiro.lancar(self.usuario, tipo, valor, descricao, forma_pagamento=forma,
                                             pedido_id=pedido)
        self._dizer(f"Lançamento registrado: {mov}")

    # ----- usuários -----
    def _menu_usuarios(self):
        self._menu("Usuários e Administração", [
            ("Listar usuários", self._listar_usuarios),
            ("Criar colaborador", self._criar_colaborador),
            ("Desativar usuário", lambda: self._alterar_usuario(False)),
            ("Reativar usuário", lambda: self._alterar_usuario(True)),
            ("Tentativas de acesso negadas", self._tentativas),
            ("Fazer backup dos dados", self._fazer_backup),
            ("Restaurar backup", self._restaurar_backup),
        ])

    def _listar_usuarios(self):
        for u in self.sistema.usuarios.listar(self.usuario):
            self._dizer(f"[{u.id}] {u.login} - {u} - {'ativo' if u.ativo else 'inativo'}")

    def _criar_colaborador(self):
        nome = self._ler("Nome: ")
        login = self._ler("Login: ")
        senha = self._ler("Senha: ")
        novo = self.sistema.usuarios.criar_colaborador(self.usuario, nome, login, senha)
        self._dizer(f"Colaborador criado: {novo.login}")

    def _alterar_usuario(self, ativar):
        login = self._ler("Login: ")
        servico = self.sistema.usuarios
        usuario = servico.ativar(self.usuario, login) if ativar else servico.desativar(self.usuario, login)
        self._dizer(f"{usuario.login}: {'ativo' if usuario.ativo else 'inativo'}")

    def _tentativas(self):
        self.usuario.exigir(Acao.GERENCIAR_USUARIOS)
        tentativas = self.sistema.banco.tentativas_negadas
        for t in tentativas:
            self._dizer(str(t))
        if not tentativas:
            self._dizer("Nenhuma tentativa negada registrada.")

    def _fazer_backup(self):
        self.usuario.exigir(Acao.GERENCIAR_USUARIOS)
        destino = self._ler("Caminho do arquivo de destino (vazio = pasta backups automática): ")
        caminho = self.sistema.banco.fazer_backup(destino or None)
        self._dizer(f"Backup realizado com sucesso: {caminho}")

    def _restaurar_backup(self):
        self.usuario.exigir(Acao.GERENCIAR_USUARIOS)
        backups = self.sistema.banco.listar_backups()
        if backups:
            self._dizer("\nBackups encontrados:")
            for i, b in enumerate(backups, 1):
                self._dizer(f"  {i}. {b.name}")
        caminho = self._ler("Informe o caminho ou nome do arquivo de backup: ")
        if not caminho:
            self._dizer("Restauração cancelada.")
            return
        caminho_path = Path(caminho)
        if not caminho_path.exists() and self.sistema.banco.caminho:
            tentativa = self.sistema.banco._armazenamento.pasta_backups / caminho
            if tentativa.exists():
                caminho_path = tentativa
        if not self._confirmar("ATENÇÃO: A restauração substituirá os dados atuais. Confirma?"):
            self._dizer("Restauração cancelada.")
            return
        self.sistema.banco.restaurar_backup(caminho_path)
        self._dizer("Dados restaurados com sucesso a partir do backup.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="AfiaFácil - gestão do serviço de afiação")
    parser.add_argument("--db", default=str(RAIZ_PROJETO / "data" / "afiafacil.json"), help="arquivo de dados (JSON)")
    args = parser.parse_args(argv)
    try:
        sistema = Sistema(args.db)
        if sistema.banco.esta_vazio():
            carregar_dados_iniciais(sistema.banco)
            print(f"Primeiro uso: dados de exemplo criados em {args.db}.")
            print("Acessos: admin / admin123  e  colaborador / colab123")
    except AfiaFacilError as erro:
        print(f"Erro: {erro}")
        return 1
    return AplicacaoCLI(sistema).executar()


if __name__ == "__main__":
    sys.exit(main())
