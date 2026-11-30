# Rastreabilidade: requisitos, modelagem UML e código

Este documento liga cada requisito da SRS (versão 2.0) às classes e métodos que o implementam e aos testes que o verificam.
O diagrama de classes está em [`diagrama_classes.png`](diagrama_classes.png) (fonte em `diagrama_classes.dot`).
As diferenças entre a especificação e a implementação estão em [`alteracoes_justificadas.md`](alteracoes_justificadas.md).

Os nomes de teste abaixo seguem o formato `Classe.método` dentro de `tests/`.

## 1. Mapeamento do diagrama de classes para o código

| Elemento UML | Código | Arquivo |
|---|---|---|
| Classe abstrata `Usuario` | `class Usuario(ABC)` com `acoes_permitidas()` abstrato | `src/afiafacil/models/usuario.py` |
| Herança `Administrador`, `Colaborador` → `Usuario` | subclasses que sobrescrevem `acoes_permitidas()` | `models/usuario.py` |
| Classe abstrata `Movimentacao` | `class Movimentacao(ABC)` com `efeito_no_caixa()` abstrato | `models/movimentacao.py` |
| Herança `Recebimento`, `Gasto`, `Devolucao` → `Movimentacao` | subclasses com `tipo` e `efeito_no_caixa()` próprios | `models/movimentacao.py` |
| Agregação `Cliente` ◇— `Pedido` (1 para 0..*) | `Cliente._pedidos`; o pedido se registra no cliente ao ser criado | `models/cliente.py`, `models/pedido.py` |
| Composição `Pedido` ◆— `Item` (1 para 1..*) | `Pedido._itens`; os itens recebem código do pedido e não existem fora dele; o último item não pode ser removido | `models/pedido.py` |
| Composição `Pedido` ◆— `Comunicacao` (0..*) | `Pedido._comunicacoes` | `models/pedido.py`, `models/registros.py` |
| Composição `Pedido` ◆— `RegistroAlteracao` (0..*) | `Pedido._historico` | `models/pedido.py`, `models/registros.py` |
| Associação `Movimentacao` → `Pedido` (0..* para 0..1) | `Movimentacao.pedido` (opcional) | `models/movimentacao.py` |
| Enumerações `StatusItem`, `TipoMovimentacao`, `CanalComunicacao` | `enum.Enum` | `models/enums.py` |
| Enumerações `Perfil` e `Acao` (dependências de `Usuario`) | `enum.Enum`; `Usuario.perfil` e `acoes_permitidas()` | `models/enums.py`, `models/usuario.py` |
| Classe `TentativaNegada` (registro de acesso negado, RF10) | `@dataclass(frozen=True)` gravada em `Banco.tentativas_negadas` | `models/registros.py`, `persistence/banco.py` |
| Persistência e backup | repositórios + `Banco` + `ArmazenamentoJSON` + arquivo JSON (`.bak`) | `persistence/` |
| Regras de negócio e permissões | serviços | `services/` |

O diagrama representa o **modelo de domínio**. As classes de apoio da arquitetura (`ClienteService`, `PedidoService`, `FinanceiroService`, `UsuarioService`, `AutenticacaoService`, `Sistema`, os repositórios, `Banco`, `ArmazenamentoJSON`, `AplicacaoCLI` e as exceções) não fazem parte do modelo de domínio e por isso não aparecem nele. Elas são descritas na seção "Estrutura do projeto" do `README.md`.

## 2. Requisitos funcionais

| Requisito | Onde está implementado | Testes |
|---|---|---|
| **RF01** Cadastro de clientes | `ClienteService.cadastrar`, `Cliente` (validação de nome e telefone) | `TestClientes.test_cadastro_persiste_e_recebe_id`, `test_cadastro_exige_nome_e_contato_validos`, `test_duplicidade_gera_aviso`, `test_duplicidade_confirmada_cadastra`; `TestCliente.*` |
| **RF02** Registro de pedidos | `PedidoService.criar`, `Pedido` (administrador e colaborador) | `TestPedidos.test_criar_pedido_com_varios_itens`, `test_pedido_sem_item_ou_cliente_e_bloqueado`, `TestPermissoes.test_colaborador_pode_criar_pedido_vinculado_a_cliente`, `TestCLI.test_colaborador_cria_pedido_pela_cli` |
| **RF03** Descrição individual dos itens | `Item.tipo`, `Item.descricao`, `Item.observacao_estado` | `TestItem.test_criacao`, `test_descricao_e_tipo_obrigatorios`; `TestPedido.test_itens_mantem_descricao_propria` |
| **RF04** Status individual dos itens | `Item.mudar_status`, `Pedido.mudar_status_item`, `Pedido.avancar`, `PedidoService.avancar` | `TestPedidos.test_fluxo_completo_de_status`, `test_status_individual_do_item`; `TestItem.test_fluxo_de_status`, `test_nao_pula_etapa_nem_volta`; `TestPermissoes.test_colaborador_nao_altera_status` |
| **RF05** Consulta de itens por cliente | `ClienteService.itens_do_cliente`, `ClienteService.buscar` | `TestClientes.test_itens_do_cliente`, `test_buscar_por_nome_e_telefone` |
| **RF06** Previsão de conclusão e retirada | `Pedido.previsao`, `Pedido.observacao_previsao` | `TestPedido.test_previsao`; `TestPedidos.test_previsao_anterior_a_abertura` |
| **RF07** Comunicação de conclusão | `Comunicacao`, `Pedido.registrar_comunicacao`, `PedidoService.registrar_comunicacao` | `TestPedidos.test_comunicacao_guarda_data_canal_e_responsavel`; `TestPedido.test_comunicacao_so_com_pedido_pronto` |
| **RF08** Movimentações financeiras | `Movimentacao`, `Recebimento`, `Gasto`, `Devolucao`, `FinanceiroService` | `TestFinanceiro.*`; `TestMovimentacao.*` |
| **RF09** Histórico do cliente | `Cliente.pedidos_ativos/entregues/cancelados`, `ClienteService.historico` | `TestClientes.test_historico_inclui_cancelados`; `TestCliente.test_historico_por_situacao` |
| **RF10** Acesso de colaboradores | `Usuario`, `Administrador`, `Colaborador` (permissão para consultar, cadastrar cliente e abrir pedido; bloqueio de status, cancelamento, edição, comunicação e financeiro), `UsuarioService`, `ServicoBase._autorizar`, `Banco.registrar_tentativa_negada` | `TestUsuarios.*`, `TestPermissoes.*`, `TestUsuario.*`, `TestCLI.test_colaborador_bloqueado_e_registrado`, `test_colaborador_bloqueado_ao_comunicar`, `test_backup_cli_bloqueado_para_colaborador` |
| **RF11** Edição de pedidos | `Pedido.editar`, `PedidoService.editar`, `adicionar_item`, `remover_item` | `TestPedidos.test_editar_pedido_preserva_o_registro`; `TestPedido.test_editar_registra_autor_data_e_resumo` |
| **RF12** Cancelamento de pedidos | `Pedido.cancelar`, `PedidoService.cancelar` | `TestPedidos.test_cancelar_mantem_historico_e_nao_apaga_pagamento`, `test_pedido_cancelado_nao_aparece_como_em_andamento`; `TestPedido.test_cancelar_sem_motivo_usa_nao_informado` |

## 3. Requisitos não funcionais

| Requisito | Situação na implementação | Testes |
|---|---|---|
| **RNF01** Usabilidade | Interface de linha de comando com menus numerados e mensagens de erro claras. A meta de tempo (5 minutos, 4 de 5 tentativas) depende de teste com usuário e não é automatizável. | `TestCLI.*` verificam as tarefas principais |
| **RNF02** Responsividade (360 px) | Não se aplica à interface em linha de comando. Foi atendido no protótipo web da TED 2. | - |
| **RNF03** Segurança | Autenticação obrigatória, permissão por perfil e senhas com PBKDF2-HMAC-SHA256 e sal individual. | `TestAutenticacao.*`, `TestUsuario.test_senha_nao_fica_em_texto_puro`, `TestBanco.test_usuarios_mantem_senha_protegida` |
| **RNF04** Custo | Somente biblioteca padrão do Python, sem dependências pagas ou externas. | - |
| **RNF05** Desempenho | Consultas e gravações com 5.000 clientes e 20.000 itens em menos de 3 segundos. | `TestDesempenho.*` |
| **RNF06** Manutenibilidade | Código em módulos `models`, `services` e `persistence`, com testes por camada. | estrutura do repositório |

## 4. Regras de negócio

| Regra | Onde está implementada | Testes |
|---|---|---|
| **RN01** Pedido vinculado a cliente | `Pedido.__init__` | `TestPedido.test_pedido_exige_cliente` |
| **RN02** Pedido com ao menos um item | `Pedido.__init__`, `Pedido.remover_item` | `TestPedido.test_pedido_exige_item`, `test_remover_ultimo_item_e_bloqueado` |
| **RN03** Descrição individual do item | `Item.descricao` | `TestItem.test_descricao_e_tipo_obrigatorios` |
| **RN04** Todo item possui status | `Item.__init__` (começa em Recebido) | `TestItem.test_criacao` |
| **RN05** Status válidos | `StatusItem`, `StatusItem.pode_ir_para` | `TestEnums.test_cinco_status_da_rn05`, `test_transicoes_permitidas` |
| **RN06** Serviço pronto deve ser comunicado | `Pedido.registrar_comunicacao`, `Pedido.comunicado` | `TestPedido.test_comunicacao_so_com_pedido_pronto` |
| **RN07** Recebimentos, gastos e devoluções distintos | classes `Recebimento`, `Gasto`, `Devolucao` | `TestMovimentacao.test_cada_classe_tem_seu_tipo`, `TestFinanceiro.test_lancamentos_ficam_separados_por_tipo` |
| **RN08** Somente usuários autorizados | `ServicoBase._autorizar` | `TestAutenticacao.test_acesso_sem_autenticar_e_bloqueado` |
| **RN09** Só o administrador altera status, confirma comunicação, cancela e edita | `Colaborador.acoes_permitidas`, `PedidoService` | `TestPermissoes.test_colaborador_nao_altera_status`, `test_colaborador_nao_cancela_edita_nem_entrega`, `test_colaborador_nao_registra_comunicacao`, `test_edicao_de_pedidos_encerrados_e_bloqueada` |
| **RN10** Entrega após confirmação | `Pedido.confirmar_entrega`, `PedidoService.confirmar_entrega` | `TestPedido.test_entrega_exige_pedido_pronto_e_confirmacao`, `TestPedidos.test_entrega_exige_confirmacao_e_lanca_recebimento` |
| **RN11** Edição preserva o pedido e registra autor e data | `Pedido.editar`, `RegistroAlteracao` | `TestPedido.test_editar_registra_autor_data_e_resumo`, `TestPedidos.test_editar_pedido_preserva_o_registro` |
| **RN12** Cancelamento preserva histórico; devolução é novo lançamento | `Pedido.cancelar`, `Devolucao`, `PedidoRepositorio.remover` bloqueado | `TestPedido.test_cancelar_preserva_pedido_e_itens`, `TestPedidos.test_pedidos_nunca_sao_excluidos`, `test_cancelar_mantem_historico_e_nao_apaga_pagamento` |

## 5. Critérios de aceitação

| Critério | Teste |
|---|---|
| CA01 Cadastrar cliente com nome e contato | `TestClientes.test_cadastro_persiste_e_recebe_id` |
| CA02 Salvar pedido sem cliente ou item | `TestPedidos.test_pedido_sem_item_ou_cliente_e_bloqueado` |
| CA03 Pedido com vários itens | `TestPedidos.test_criar_pedido_com_varios_itens` |
| CA04 Administrador altera status | `TestPedidos.test_fluxo_completo_de_status` |
| CA05 Colaborador não altera status | `TestPermissoes.test_colaborador_nao_altera_status` |
| CA06 Consultar histórico | `TestClientes.test_historico_inclui_cancelados` |
| CA07 Previsão e comunicação | `TestPedido.test_previsao`, `TestPedidos.test_comunicacao_guarda_data_canal_e_responsavel` |
| CA08 Recebimento, gasto e devolução | `TestFinanceiro.test_lancamentos_ficam_separados_por_tipo` |
| CA09 Editar pedido | `TestPedidos.test_editar_pedido_preserva_o_registro` |
| CA10 Cancelar pedido pago | `TestPedidos.test_cancelar_mantem_historico_e_nao_apaga_pagamento` |
| CA11 Tela móvel sem rolagem horizontal | Não se aplica à interface em linha de comando (atendido no protótipo web) |
| CA12 Acesso não autorizado | `TestAutenticacao.test_acesso_sem_autenticar_e_bloqueado`, `TestPermissoes.*` |

## 6. Pilares da POO e métodos especiais

| Item | Onde |
|---|---|
| Encapsulamento | atributos privados com `@property` e validação em `Cliente`, `Item`, `Pedido`, `Movimentacao`, `Usuario`; o status do item só muda por `mudar_status()` |
| Herança | `Administrador`/`Colaborador` e `Recebimento`/`Gasto`/`Devolucao` |
| Polimorfismo | `acoes_permitidas()` e `efeito_no_caixa()` sobrescritos em cada subclasse |
| Abstração | `Usuario` e `Movimentacao` são classes abstratas (`ABC`) |
| `__str__` | `Cliente`, `Item`, `Pedido`, `Usuario`, `Movimentacao`, `Comunicacao`, `RegistroAlteracao` |
| `__repr__` | `Cliente`, `Item`, `Pedido`, `Usuario`, `Movimentacao` |
| `__eq__` e `__hash__` | `Cliente`, `Pedido`, `Movimentacao` (por código) e `Usuario` (por login) |
| `__len__` e `__iter__` | `Pedido`: quantidade e percurso dos itens |

## 7. Divergência entre versões do documento de requisitos (TED 03)

O documento formal presente na pasta de entrega (`1_ENVIAR_na_plataforma/Documento_Tecnico_AfiaFacil_TED03_com_UML.pdf`) adota a numeração **RF01–RF12**, **RNF01–RNF06** (`RNF06`: Manutenibilidade), **RN01–RN12** e **CA01–CA12** (`CA11`: Tela móvel 360 px).

Existe também a referência à versão consolidada de 26 páginas da TED 03 (com numeração expandida até **RNF07**, **RN15** e **CA17**), cujo arquivo fonte não consta neste diretório local para extração literal de `RN13–RN15` e `CA12–CA15`. Para não misturar requisitos nem inventar enunciados ausentes, registra-se abaixo a rastreabilidade específica dos itens identificados dessa versão:

| Item (versão 26 pág.) | Situação na implementação TED 04 | Onde está no código / Testes | Limitações e justificativas |
|---|---|---|---|
| **RNF06** Backup e continuidade | **Atendido localmente** | `ArmazenamentoJSON.criar_backup`, `ArmazenamentoJSON.restaurar_backup`, `Banco.fazer_backup`, `Banco.restaurar_backup`, `AplicacaoCLI._fazer_backup`, `_restaurar_backup` / `TestArmazenamento.test_backup_e_restauracao`, `TestBanco.test_banco_fazer_backup_e_restaurar`, `TestBanco.test_restauracao_invalida_preserva_arquivo_principal_e_memoria`, `TestCLI.test_backup_cli_administrador` | Solução exclusivamente local em arquivos `.bak` dentro de `data/backups/`, sem replicação em nuvem ou banco externo. |
| **RNF07** Expansibilidade | **Atendido** | Arquitetura modular em camadas (`models`, `services`, `persistence`, `cli`); classes abstratas `Usuario` e `Movimentacao` com polimorfismo (`acoes_permitidas()`, `efeito_no_caixa()`) | Permite adicionar novos perfis, canais e tipos de movimentação sem alterar o núcleo de domínio. |
| **CA11** Situação financeira Pago/Pendente | **Parcialmente atendido** | `FinanceiroService.valor_pago_liquido`, `FinanceiroService.valor_a_receber`, `PedidoService.confirmar_entrega` / `TestFinanceiro.*`, `TestPedidos.test_entrega_exige_confirmacao_e_lanca_recebimento` | O saldo pago e o valor pendente são calculados dinamicamente a partir das movimentações vinculadas ao pedido, mas não há um rótulo/campo explícito `"Pago"`/`"Pendente"` exibido na listagem da CLI. |
| **CA16** Utilização em smartphone | **Não atendido (CLI)** | Não aplicável à interface de terminal (`AplicacaoCLI`) | A aplicação TED 04 é uma CLI em Python puro; o uso responsivo em smartphone foi demonstrado no protótipo web da TED 02 e não é atendido no terminal. |
| **CA17** Backup e restauração | **Atendido localmente** | `Banco.fazer_backup`, `Banco.restaurar_backup` (com validação integral em memória antes de alterar o arquivo principal) / `TestBanco.test_banco_fazer_backup_e_restaurar`, `TestBanco.test_restauracao_invalida_preserva_arquivo_principal_e_memoria`, `TestCLI.test_backup_cli_administrador` | Operação restrita ao Administrador; backups inválidos ou com relacionamentos quebrados são rejeitados sem corromper o arquivo principal. |
| **RN13–RN15** e **CA12–CA15** | **Pendente de referência local** | — | Os enunciados literais desses códigos na versão de 26 páginas não constam no material local; aguardam anexação do documento fonte para vinculação formal. |
