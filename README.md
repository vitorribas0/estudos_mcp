# estudos_mcp

Repositório de estudos e implementação de uma aplicação de multiagentes voltada para detecção de anomalias em bases de transações, com foco em MCP, tools via stdio, prompts versionados em arquivos .md, uso de recursos para descoberta de schema e orquestração analítica orientada por linguagem natural.

## Visão do projeto

O objetivo deste projeto é permitir que uma pessoa de negócio envie uma base transacional e descreva, em linguagem natural, o que deseja investigar.

Exemplos:

- "Quero saber quais são os centros de custo com mais gastos"
- "Quero identificar despesas fora do padrão por fornecedor"
- "Quero analisar quais unidades estão com comportamento anômalo nos últimos meses"

A aplicação deve transformar esse pedido em um fluxo analítico completo, sem exigir que o usuário seja cientista de dados.

## Problema que a solução resolve

Em muitos cenários, o usuário sabe qual dor de negócio quer investigar, mas não sabe:

- quais colunas usar
- como limpar e preparar a base
- como agregar os dados
- quais features derivar
- como detectar outliers de forma consistente
- como interpretar o resultado final

Esse projeto propõe um sistema de IA multiagente que toma essa intenção de negócio e a converte em uma análise estruturada, explicável e conversacional.

## Resultado esperado

Ao final do fluxo, o sistema deve ser capaz de:

- receber a base de transações do usuário
- entender a pergunta de negócio
- inspecionar schema, colunas e contexto dos dados
- decidir quais transformações de ETL são necessárias
- criar features estratégicas para a análise
- agrupar os dados em níveis adequados
- aplicar técnicas de detecção de outliers
- devolver uma resposta clara com achados e recomendações
- permitir uma conversa posterior sobre o resultado gerado

## Conceito central

O ponto mais importante deste projeto não é apenas rodar um cálculo estatístico simples.

O diferencial está em fazer a IA decidir, com base no problema do usuário, quais representações analíticas precisam ser criadas antes da detecção de anomalias.

Ou seja, a solução deve ser capaz de ir além da base crua e construir features úteis, por exemplo:

- gasto total por centro de custo
- média mensal por unidade
- frequência de transações por fornecedor
- ticket médio por categoria
- desvio em relação ao histórico
- proporção de gasto por tipo de despesa
- variação entre períodos
- concentração de gastos em poucos itens

Essas features podem ser derivadas dinamicamente conforme o contexto do problema informado pelo usuário.

## Arquitetura proposta

### 1. Agente de interação

Responsável por:

- conversar com o usuário
- entender o objetivo da análise
- pedir contexto adicional quando necessário
- traduzir a intenção de negócio para uma especificação analítica

Saída esperada:

- objetivo da análise
- hipótese investigativa
- métricas relevantes
- granularidade desejada
- recortes temporais ou organizacionais

### 2. Agente de entendimento de dados

Responsável por:

- inspecionar o schema da base
- identificar colunas disponíveis
- classificar tipos de dados
- localizar colunas de valor, tempo, entidade e categoria
- sugerir possíveis mapeamentos semânticos

Esse agente pode usar resources do MCP para consultar metadata, schema de tabelas e descrições associadas às fontes.

### 3. Agente de planejamento analítico

Responsável por decidir:

- quais colunas devem entrar na análise
- quais agregações fazem sentido
- quais features de engenharia devem ser criadas
- qual estratégia de segmentação ou agrupamento usar
- qual método de detecção de anomalias aplicar para aquele caso

Esse é o agente mais importante da solução, porque ele transforma a intenção do usuário em estratégia analítica.

### 4. Tool de ETL

Responsável por executar a preparação dos dados, por exemplo:

- limpeza de colunas
- normalização de tipos
- tratamento de nulos
- padronização de categorias
- parsing de datas
- agregações por grupo
- criação de colunas derivadas

Essa tool não decide a estratégia sozinha. Ela executa o plano gerado pelo agente analítico.

### 5. Tool de detecção de anomalias

Responsável por aplicar os métodos definidos no planejamento, como:

- desvio padrão
- z-score
- IQR
- comparação com histórico
- análise por grupo
- regras híbridas com contexto de negócio

O primeiro método pode ser simples, como desvio padrão, mas a arquitetura deve permitir evoluir para abordagens mais robustas.

### 6. Agente de interpretação

Responsável por:

- traduzir os achados em linguagem de negócio
- resumir os principais outliers
- explicar por que determinada entidade foi marcada
- sugerir hipóteses e próximos passos

Exemplo de saída:

- centros de custo com maior gasto absoluto
- grupos com maior desvio em relação à média
- fornecedores com comportamento fora do padrão
- períodos com aumento atípico

### 7. Agente conversacional pós-análise

Depois que a tool gerar o resultado final, esse resultado deve voltar para a IA para habilitar uma conversa contínua com o usuário.

Esse agente deve permitir perguntas como:

- "Resume isso para mim"
- "Quais foram os principais achados?"
- "Me dê dicas do que investigar primeiro"
- "Explique por que esse centro de custo apareceu como anomalia"
- "Existe algum fornecedor que merece auditoria?"

Isso transforma o sistema em uma experiência analítica interativa, e não apenas em uma execução pontual.

## Fluxo ponta a ponta

1. O usuário envia a base de transações.
2. O usuário descreve o problema em linguagem natural.
3. O agente de interação interpreta a necessidade.
4. O agente de entendimento de dados inspeciona schema e colunas disponíveis.
5. O agente de planejamento decide agregações, features e estratégia analítica.
6. A tool de ETL prepara os dados conforme o plano.
7. A tool de detecção de anomalias executa a análise.
8. O agente de interpretação transforma os resultados em resposta de negócio.
9. O resultado estruturado volta para a IA conversacional.
10. O usuário pode explorar, resumir e discutir os achados.

## Papel do MCP no projeto

O MCP entra como base de integração e orquestração entre agentes, tools e recursos.

Possibilidades de uso neste repositório:

- tools via stdio para ETL e análise
- prompts versionados em arquivos .md
- resources para consulta de schema e metadata
- separação clara entre decisão do agente e execução da tool
- composição de múltiplos agentes com responsabilidades específicas

## Princípios de design

- o usuário fala em linguagem de negócio, não em termos técnicos
- a IA decide a estratégia com base no contexto da pergunta
- as tools executam operações determinísticas e rastreáveis
- o pipeline deve ser explicável
- o resultado final precisa ser reutilizável em conversa posterior
- a arquitetura deve permitir evolução de regras simples para métodos mais avançados

## Exemplo de caso de uso

Entrada do usuário:

"Quero saber quais são os centros de custos com mais gastos e quais deles estão fora do padrão."

Interpretação esperada:

- identificar colunas relacionadas a centro de custo, valor, data e categoria
- agregar gastos por centro de custo
- criar medidas como total, média, frequência, variação temporal e participação relativa
- comparar os grupos entre si e contra histórico
- detectar outliers com base em desvio padrão ou outra estratégia definida
- devolver ranking, explicação e recomendações

## Estrutura esperada da solução

Ao longo da evolução do projeto, a implementação pode ser organizada em módulos como:

- agentes de orquestração
- prompts em markdown
- tools MCP via stdio
- camada de ingestão e ETL
- camada de feature engineering
- camada de detecção de anomalias
- camada de interpretação e resposta

## Roadmap inicial

- definir arquitetura base dos agentes
- estruturar prompts em arquivos .md
- criar tool de inspeção de schema
- criar tool de ETL orientada por plano
- implementar primeira versão da detecção com desvio padrão
- criar formato de saída estruturada para interpretação
- habilitar conversa pós-análise com o resultado produzido

## Status do repositório

Neste momento, o repositório está sendo usado como base de estudo e definição arquitetural. A próxima etapa é transformar essa visão em uma estrutura implementável de agentes, prompts, tools e contratos de dados.

## Decisoes ja definidas para o MVP

- a entrada inicial sera por upload de arquivo feito pelo usuario
- os formatos suportados na primeira fase sao CSV, Excel e SQLite
- quando o Excel tiver mais de uma aba, o sistema deve perguntar ao usuario qual aba analisar
- quando o SQLite tiver mais de uma tabela, o sistema deve perguntar ao usuario qual tabela analisar
- a primeira interface sera uma aplicacao simples em Streamlit
- os resultados da analise precisarao ser persistidos para conversa posterior
- o agente deve perguntar ao usuario quando houver ambiguidade relevante
- a decisao sobre quais colunas sao mais importantes deve ficar com o agente

## Estado atual do MVP

Ja existe uma primeira base executavel para a etapa de leitura e entendimento dos dados:

- upload de arquivos CSV, Excel e SQLite
- servidor FastMCP para expor tools via stdio
- deteccao automatica do formato
- listagem de abas do Excel
- listagem de tabelas do SQLite
- selecao interativa quando houver mais de uma opcao
- geracao de preview da tabela
- geracao de schema padronizado
- profiling basico por coluna
- inferencia inicial de papel semantico por coluna
- interacao inicial com agente via chat
- prompts do agente versionados em arquivos .md

Essa etapa entrega o contexto minimo para o agente decidir o ELT com mais seguranca.

## Estrutura inicial implementada

- app Streamlit em app.py
- servidor MCP em mcp_server.py
- prompts em markdown na pasta prompts
- contratos de dados em src/estudos_mcp/models.py
- leitura de fontes em src/estudos_mcp/ingestion.py
- client MCP local em src/estudos_mcp/mcp_client.py
- profiling e preview em src/estudos_mcp/profiling.py
- integracao do agente Groq em src/estudos_mcp/agent.py

## Como executar

1. Ative a virtualenv do projeto.
2. Instale as dependencias com o arquivo requirements.txt.
3. Crie um arquivo .env local com base em .env.example.
4. Defina GROQ_API_KEY no .env.
5. Rode a aplicacao com o comando streamlit run app.py.

## MCP atual

O projeto agora usa FastMCP para expor a camada de leitura e profiling da base.

Tools MCP existentes:

- detect_source_format
- get_source_entities
- inspect_data_source

Resource MCP existente:

- config://capabilities

O Streamlit usa essas tools via stdio por meio do client local, em vez de chamar a camada de ingestao diretamente.

## Agente e prompts

O chat do agente usa o perfil estruturado da base carregada como contexto e envia esse contexto para um modelo da Groq.

Prompts atuais:

- prompts/analysis_agent_system.md
- prompts/analysis_agent_output_contract.md

Esses arquivos podem ser evoluidos sem alterar a logica principal da app.

## Proximo passo recomendado

Com a leitura da base pronta, o proximo passo natural e implementar o plano analitico que o agente vai produzir a partir de:

- pergunta do usuario
- schema inferido
- preview da tabela
- sinais semanticos das colunas

Esse plano deve decidir:

- qual entidade sera analisada
- quais colunas entram na analise
- quais agregacoes precisam ser feitas
- quais features devem ser criadas
- qual estrategia inicial de deteccao de anomalia sera aplicada
