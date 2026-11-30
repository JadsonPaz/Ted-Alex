# AfiaFácil - Sistema de Apoio à Gestão do Serviço de Afiação de Alicates e Tesouras

Projeto integrador (TED 04) das disciplinas de Algoritmos e Programação Avançada e Análise e Engenharia de Sistemas, do curso de Análise e Desenvolvimento de Sistemas do UNIBALSAS.

O sistema controla clientes, pedidos com vários itens, status de cada item, previsão de entrega, comunicação ao cliente, entrega, edição e cancelamento de pedidos e as movimentações financeiras (recebimentos, gastos e devoluções). Ele implementa em Python orientado a objetos os requisitos da SRS e o diagrama de classes do projeto.

## Integrantes

| Nome | Matrícula |
|---|---|
| Erik Alves de Sousa | 26.1.19172 |
| Gilberto Pinto de Souza Filho | 26.1.16244 |
| Jadson Paz Sales | 26.1.13308 |
| Jônatas Lopes Pinto | 26.1.18463 |
| Victor Gabriel Guida Lima | 26.1.13209 |

## Requisitos para executar

- Python 3.11 ou superior.
- Nenhuma dependência externa: só a biblioteca padrão.

## Instalação

```bash
git clone <link-do-repositorio>
cd afiafacil
```

Não é preciso instalar nada. Se preferir instalar o pacote, use `pip install -e .`, o que cria o comando `afiafacil`.

## Como iniciar a aplicação

```bash
python run.py
```

No primeiro uso o sistema cria o arquivo `data/afiafacil.json` com os dados de exemplo do protótipo (5 clientes, 5 pedidos e 6 movimentações). Para recriar esses dados do zero:

```bash
python scripts/seed.py --recriar
```

Para usar outro arquivo de dados: `python run.py --db caminho/arquivo.json`.

### Acessos de exemplo

| Perfil | Login | Senha |
|---|---|---|
| Administrador | `admin` | `admin123` |
| Colaborador | `colaborador` | `colab123` |

As senhas podem ser trocadas na criação com `python scripts/seed.py --senha-admin ... --senha-colaborador ...`. No arquivo de dados elas ficam guardadas apenas como hash.

### O que cada perfil pode fazer

| Ação | Administrador | Colaborador |
|---|---|---|
| Consultar clientes e pedidos | sim | sim |
| Cadastrar clientes | sim | sim |
| Registrar comunicação ao cliente | sim | sim |
| Registrar pedidos, alterar status, confirmar entrega, editar e cancelar | sim | não |
| Financeiro (lançar e consultar) | sim | não |
| Excluir cliente sem pedidos | sim | não |
| Gerenciar usuários e ver tentativas negadas | sim | não |

Tentativas de usar uma função proibida são bloqueadas e registradas (menu Usuários, opção "Tentativas de acesso negadas").

### Exemplo de uso

1. Entre como `admin`.
2. Menu **Pedidos**, opção **Novo pedido**: informe o código do cliente (por exemplo `1`), cadastre os itens e a previsão.
3. **Avançar etapa do pedido**: `Em afiação` e depois `Pronto`.
4. **Registrar comunicação ao cliente**: canal `WhatsApp`.
5. **Confirmar entrega**: informe quem confirmou. O recebimento do valor pendente é lançado no financeiro.
6. Em **Financeiro**, confira o resumo.

## Como executar os testes

Na pasta do projeto:

```bash
python -m unittest
```

Para ver o nome de cada teste: `python -m unittest -v`. Para rodar um arquivo só: `python -m unittest tests.test_models`.

A suíte tem mais de 170 testes (`unittest`) e todos devem passar. Ela cobre modelos, serviços e permissões, persistência em arquivo, a interface de linha de comando e o desempenho (RNF05).

## Estrutura do projeto

```text
afiafacil/
├── README.md
├── pyproject.toml
├── requirements.txt
├── run.py                       # inicia o sistema sem instalar
├── src/afiafacil/
│   ├── exceptions.py            # exceções do domínio
│   ├── cli.py                   # interface de linha de comando
│   ├── models/                  # classes do diagrama UML
│   │   ├── enums.py             # StatusItem, TipoMovimentacao, CanalComunicacao, Perfil, Acao
│   │   ├── usuario.py           # Usuario (abstrata), Administrador, Colaborador
│   │   ├── cliente.py           # Cliente
│   │   ├── pedido.py            # Pedido (compõe Item, Comunicacao e RegistroAlteracao)
│   │   ├── item.py              # Item
│   │   ├── movimentacao.py      # Movimentacao (abstrata), Recebimento, Gasto, Devolucao
│   │   └── registros.py         # Comunicacao, RegistroAlteracao, TentativaNegada
│   ├── services/                # regras de negócio e permissões
│   └── persistence/             # arquivo JSON, repositórios e carga inicial
├── tests/                       # testes automatizados
├── data/dados_iniciais.json     # dados de exemplo (os mesmos do protótipo)
├── scripts/seed.py              # carga inicial
└── docs/
    ├── diagrama_classes.png     # diagrama de classes UML (fonte: diagrama_classes.dot)
    ├── rastreabilidade.md       # requisitos, UML, código e testes
    └── alteracoes_justificadas.md
```

## Persistência

Os dados ficam em um único arquivo JSON (`data/afiafacil.json`). Cada operação de cadastro, atualização ou exclusão grava o arquivo, que é substituído de forma atômica (gravação em arquivo temporário e troca). Ao abrir o sistema os dados são carregados e as referências entre objetos (pedido para cliente, movimentação para pedido) são refeitas. Se o arquivo estiver corrompido o sistema avisa e não o sobrescreve.

## Aplicação dos pilares da POO

- **Encapsulamento:** atributos privados com `@property` e validação (nome, telefone, valores, datas). O status do item só muda por `mudar_status()`, que respeita o fluxo permitido.
- **Herança:** `Administrador` e `Colaborador` herdam de `Usuario`. `Recebimento`, `Gasto` e `Devolucao` herdam de `Movimentacao`.
- **Polimorfismo:** `acoes_permitidas()` e `efeito_no_caixa()` têm comportamento próprio em cada subclasse.
- **Abstração:** `Usuario` e `Movimentacao` são classes abstratas (`ABC`).
- **Relacionamentos:** agregação (`Cliente` e `Pedido`), composição (`Pedido` com `Item`, `Comunicacao` e `RegistroAlteracao`) e associação (`Movimentacao` com `Pedido`).
- **Métodos especiais:** `__str__`, `__repr__`, `__eq__`, `__hash__`, `__len__` e `__iter__`.

## Rastreabilidade

- Requisitos, regras de negócio e critérios de aceitação ligados às classes e aos testes: [`docs/rastreabilidade.md`](docs/rastreabilidade.md).
- Diferenças entre a especificação e a implementação, com justificativa: [`docs/alteracoes_justificadas.md`](docs/alteracoes_justificadas.md).
- Diagrama de classes: [`docs/diagrama_classes.png`](docs/diagrama_classes.png).

## Documento de referência

O documento técnico com os requisitos e o diagrama de classes (TED 03 de Análise e Engenharia de Sistemas) é entregue em PDF na plataforma acadêmica, junto com o link deste repositório.
