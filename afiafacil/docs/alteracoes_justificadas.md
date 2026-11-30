# Alterações e decisões em relação à especificação

A SRS (versão 2.0) deixou alguns pontos em aberto e a implementação exigiu escolhas. Cada uma está registrada aqui com a justificativa.

| # | Decisão | Justificativa |
|---|---|---|
| 1 | O diagrama de classes (`diagrama_classes.png`) parte das entidades do modelo conceitual da SRS (seção 4.11.3): Cliente, Pedido, Item, Movimentação e Usuário. | É a modelagem de dados que a SRS define. |
| 2 | Foram acrescentadas as classes `Comunicacao` e `RegistroAlteracao`, compostas em `Pedido`. | A SRS exige registrar data, canal e responsável da comunicação (RF07) e autor, data e resumo das edições (RN11). Cada um precisa de uma estrutura própria. |
| 3 | `Usuario` virou classe abstrata com `Administrador` e `Colaborador`. | O perfil define as permissões (RN09). A herança com `acoes_permitidas()` sobrescrito evita `if` por perfil espalhados pelo código. |
| 4 | `Movimentacao` virou classe abstrata com `Recebimento`, `Gasto` e `Devolucao`. | A RN07 pede categorias distintas. Cada subclasse define seu efeito no caixa. |
| 5 | O status geral do pedido é calculado a partir dos itens, não armazenado. | A SRS define o status por item (RF04). Calcular o geral evita inconsistência entre pedido e itens. |
| 6 | O status só avança (Recebido, Em afiação, Pronto, Entregue). Cancelado vale para qualquer etapa antes da entrega. | A SRS pede que o administrador altere "para etapa válida" (RF04). Voltar etapa não foi previsto. |
| 7 | O colaborador pode apenas consultar clientes e pedidos, cadastrar clientes e registrar comunicação. | A SRS lista "inserir informações permitidas" no perfil, mas os casos de uso (4.11.1) listam só essas três ações. |
| 8 | A confirmação de entrega lança automaticamente o recebimento do valor que ainda não foi pago. | Comportamento já existente no protótipo da TED 2. Evita cobrar duas vezes quando houve sinal. |
| 9 | A comunicação de conclusão só pode ser registrada com o pedido pronto. | RF07: "quando o serviço estiver pronto". |
| 10 | Pedido entregue ou cancelado não pode ser editado, e pedido com item entregue não pode ser cancelado. | Preserva o histórico e os valores já recebidos (RN11 e RN12). |
| 11 | Foi incluída a exclusão de cliente sem pedidos. | A atividade pede operações de exclusão na persistência. A SRS não prevê exclusões. Fica restrita a cadastros sem histórico (RN12). |
| 12 | A persistência usa um único arquivo JSON (`data/afiafacil.json`), gravado de forma atômica. | A SRS (4.8.2) deixou a persistência para definição. JSON atende o RNF04 (custo zero), dispensa instalação e é suficiente para o volume do RNF05, o que o teste de desempenho confirma. |
| 13 | A interface é de linha de comando. | A atividade pede um sistema em Python. O protótipo web da TED 2 continua sendo a evidência de interface. RNF02 e CA11 (tela móvel) não se aplicam à linha de comando. |
| 14 | O telefone é obrigatório e validado (DDD mais 10 ou 11 dígitos). | A SRS exige "ao menos um contato válido" (RF01). |
| 15 | A numeração dos pedidos começa em 101. | Mantém a numeração do protótipo (#101, #102...). |
| 16 | Os dados iniciais são os mesmos do protótipo (5 clientes, 5 pedidos, 6 movimentações). | Os totais financeiros (R$ 125,00 recebidos, R$ 103,50 em gastos, R$ 15,00 devolvidos e saldo de R$ 6,50) são os da captura de tela da SRS e conferidos em teste. |
| 17 | Senhas com no mínimo 6 caracteres, guardadas com PBKDF2-HMAC-SHA256 e sal individual. | RNF03: senhas não podem ficar em texto puro. |
| 18 | Os testes usam `unittest`. | Está na biblioteca padrão e permite rodar a suíte sem instalar nada. |
| 19 | A busca de clientes só trata o termo como telefone quando ele contém apenas dígitos e símbolos de telefone. | Um teste de desempenho mostrou que termos mistos, como "Cliente 4999", casavam com telefones por engano. |
| 20 | As classes de serviço, os repositórios, `Banco`, `ArmazenamentoJSON`, `Sistema` e `AplicacaoCLI` não aparecem no diagrama de classes. | O diagrama representa o modelo de domínio (SRS 4.11.3). Essas classes são da arquitetura da implementação: regras de negócio e permissões (`services`), persistência (`persistence`) e interface (`cli`). |
| 21 | A CLI trata como erro de validação qualquer número digitado com letras, inclusive nos campos opcionais (número do pedido em movimentações e código do item na edição), e encerra com mensagem em Ctrl+C. | Revisão final: esses campos faziam o programa encerrar com erro. Há testes automatizados para os três casos. |
