# Decisões técnicas

Tempos medidos dentro da imagem, sem rede, em um notebook com 7,6 GB de RAM no
WSL. "Amostra" são os 60 eventos de `data/amostra/`; "200 mil" e "5 milhões" são
volumes do mesmo gerador. Os tempos incluem a partida do processo e do Spark.

## Arquitetura geral

Decisões tomadas no planejamento, antes da implementação. O desenho está em
[`planejamento.md`](planejamento.md). Os estágios locais já foram
implementados; as entradas seguintes trazem as medições.

### Arquitetura local enxuta
- **Problema:** executar os estágios sobre `data/amostra/` (60 eventos, 10 produtos, 15 reviews) de forma isolada, em um container sem rede e sem credenciais AWS.
- **Escolha:** um único container com Python 3.10, JDK 17 e as bibliotecas de `requirements.txt`. PySpark em modo local, consumo em fluxo com Spark Structured Streaming lendo arquivos, catálogo em modelo de documento no próprio processo e API com a biblioteca padrão. O objetivo local é testar a lógica.
- **Alternativas consideradas:** Kafka e MongoDB reais dentro da imagem, iniciados pelo `run.sh`. Ficaria mais próximo dos laboratórios, com broker e banco de documentos de verdade.
- **Por que a escolha:** o `events.jsonl` da amostra tem 7.730 bytes e o catálogo tem 10 documentos, volume que não pede serviços dedicados. A correção executa cada estágio isoladamente e sem rede, então subir um broker e um banco a cada execução acrescentaria tempo de partida, tamanho de imagem e pontos de falha, e um estágio que não executa não pontua.
- **Limitações e riscos:** não exercita o que é próprio de um broker (partições, *offsets*, vários consumidores) nem de um banco de documentos (índices, persistência, distribuição). A modelagem de documento e a agregação precisam ficar explícitas no código para demonstrar a competência.
- **O que mudaria em outro cenário:** com eventos chegando continuamente de vários produtores, ou com o catálogo sendo atualizado e consultado por várias aplicações, passaríamos a usar um broker e um banco de documentos dedicados.

### Kafka como evolução condicional na nuvem
- **Problema:** decidir se a ingestão em escala (5 milhões de eventos) precisa de um serviço de mensageria.
- **Escolha:** começar sem Kafka: os arquivos do dataset em escala são enviados para `raw/` no S3. O Kafka, ou outro serviço de streaming, é avaliado na etapa de nuvem e só entra se fizer sentido.
- **Alternativas consideradas:** incluir o Kafka desde o início, no ambiente local e na nuvem.
- **Por que a escolha:** a origem é um gerador que produz arquivos prontos, e o enunciado pede que eles sejam enviados sem alteração para `raw/`. Primeiro validamos a lógica localmente e o pipeline em lote.
- **Limitações e riscos:** o pipeline na nuvem não demonstra ingestão em tempo real. O serviço gerenciado de Kafka pode não estar liberado no Learner Lab e consome crédito enquanto ligado (a confirmar em *AWS Details*). Se não houver opção viável, o Kafka fica documentado como arquitetura futura.
- **O que mudaria em outro cenário:** com eventos gerados em tempo real e necessidade de resposta em segundos (por exemplo, acompanhar o funil ao vivo), um broker antes do `raw/` passaria a ser necessário.

## Ambiente de execução
- **Problema:** construir um ambiente com Python 3.10, JDK 17 e as versões de `requirements.txt`, executável sem rede.
- **Escolha:** imagem `python:3.10-slim-bookworm`, com `openjdk-17-jdk-headless`, `procps` (usado pelos scripts do Spark) e `pip install -r requirements.txt`. O `Dockerfile` copia o código e corrige permissão e fim de linha do `run.sh`.
- **Alternativas consideradas:** partir de uma imagem pronta do Spark (versões de Python e bibliotecas não seriam as pedidas) ou da imagem `python` completa (maior, sem ganho).
- **Por que a escolha:** controla exatamente as três exigências do enunciado e os 10 estágios com saída executam com `--network none`.
- **Limitações e riscos:** os pacotes do `apt` não têm versão fixada. Com `--user` e um UID inexistente na imagem o Spark não inicia; use o usuário padrão.
- **O que mudaria em outro cenário:** se a imagem precisasse rodar com UID arbitrário (por exemplo, em um cluster com essa restrição), criaríamos o usuário na entrada do container.

## wordcount
- **Problema:** contar palavras dos títulos de produto seguindo o paradigma MapReduce (10 linhas na amostra, 250 mil em escala).
- **Escolha:** RDD com as fases explícitas no código: `flatMap` (map), `mapPartitions` (combine), `partitionBy` (shuffle) e `mapPartitions` (reduce). A ordenação final é feita no *driver*.
- **Alternativas consideradas:** `reduceByKey`, que faz combine, shuffle e reduce em uma chamada; ou Hadoop MapReduce, que exigiria um ambiente Hadoop na imagem.
- **Por que a escolha:** deixa cada fase visível, como o enunciado pede. O vocabulário é pequeno (18 palavras distintas em escala), então o combine reduz o shuffle a poucos pares por partição. Amostra: 10,3 s; 250 mil títulos: 12 s.
- **Limitações e riscos:** mais código que `reduceByKey`. O `collect` supõe vocabulário que cabe na memória do *driver*.
- **O que mudaria em outro cenário:** com texto livre e vocabulário de milhões de termos, ordenaríamos de forma distribuída e usaríamos DataFrames.

## stream
- **Problema:** contar eventos por tipo consumindo o `events.jsonl` como fluxo.
- **Escolha:** Spark Structured Streaming sobre uma pasta observada. O estágio divide o arquivo em 6 partes (simulando o produtor) e consome uma por micro-lote (`maxFilesPerTrigger=1`, `availableNow`), com saída `complete`. Linha corrompida interrompe o fluxo (`FAILFAST`).
- **Alternativas consideradas:** Kafka como broker (veja Arquitetura geral) ou DStreams, a API antiga de streaming.
- **Por que a escolha:** o estado são só 3 chaves e não exige serviço externo. Amostra: 14,0 s, com 6 micro-lotes verificados em teste; 5 milhões: de 28 a 77 s em repetições na mesma máquina, conforme a carga e o cache.
- **Limitações e riscos:** a divisão lê o arquivo duas vezes antes do consumo. Não há chegada em tempo real, janelas nem tolerância a atraso.
- **O que mudaria em outro cenário:** com eventos contínuos, a origem seria um broker e a agregação teria janelas de tempo com *watermark*.

## NoSQL
- **Problema:** contar produtos por categoria a partir do catálogo em `products.json`, com *parser* e *printer*.
- **Escolha:** modelo de **documento**: cada produto é um documento identificado por `product_id`, em uma coleção em memória com agregação por grupo (equivalente a `$group` com `$sum`). O *parser* normaliza tipos e rejeita documento incompleto e preço não finito; a coleção rejeita chave duplicada. No modelo, o catálogo é a coleção, cada produto é um documento, `product_id` é a chave (`_id`) e a contagem é o grupo por `category`.
- **Alternativas consideradas:** chave-valor (como o Redis), que exigiria percorrer ou manter contadores por categoria; MongoDB real na imagem.
- **Por que a escolha:** o produto é um registro autocontido, com todos os dados lidos juntos pelo id e agrupado por um atributo do próprio documento, sem necessidade de join. Executa em 0,2 s, sem Spark. O *round-trip* é testado com `hypothesis`.
- **Limitações e riscos:** todo o catálogo fica em memória, sem índices secundários, persistência ou distribuição. O *parser* mantém só os 5 campos do contrato, então atributos extras são descartados.
- **O que mudaria em outro cenário:** com catálogo grande, atualizado e consultado por várias aplicações, usaríamos um banco de documentos.

## RDD
- **Problema:** somar a receita de compras por usuário com a API de baixo nível.
- **Escolha:** `textFile` → `filter` → `map` → `reduceByKey` → `sortByKey`, somando com `Decimal`.
- **Alternativas consideradas:** `groupByKey` seguido de soma, que enviaria todos os valores pela rede; soma em `float`, sujeita a erro de arredondamento.
- **Por que a escolha:** há no máximo 50 usuários e cerca de 500 mil compras em escala: `reduceByKey` soma antes do shuffle e transfere poucos pares. 5 milhões de eventos: 31 s.
- **Limitações e riscos:** o JSON é interpretado em Python, sem esquema nem otimizador; `Decimal` é mais lento que `float`.
- **O que mudaria em outro cenário:** para dados estruturados sem a exigência do tema, usaríamos DataFrames.

## SQL
- **Problema:** receita por categoria, juntando eventos e produtos em Parquet.
- **Escolha:** `read.parquet`, *views* temporárias e a agregação em SQL, com o preço convertido para `DECIMAL(18,2)`.
- **Alternativas consideradas:** a mesma consulta pela API de DataFrame (`groupBy`/`agg`).
- **Por que a escolha:** o enunciado pede SQL, a consulta fica legível para quem analisa, e o Parquet permite ler só as colunas usadas (3.468.791 bytes contra 25.881.119 do JSONL com 200 mil eventos). 200 mil: 12,1 s; 5 milhões: 26 s.
- **Limitações e riscos:** o *inner join* descarta compra de produto fora do catálogo e omite categoria sem venda.
- **O que mudaria em outro cenário:** se houvesse eventos sem produto correspondente, usaríamos *left join* com uma categoria desconhecida e mediríamos a perda.

## ML
- **Problema:** treinar e avaliar o modelo de conversão com a configuração fixada.
- **Escolha:** pandas e scikit-learn, com `price`, `price_ratio` e `user_bucket`; `event_type_idx` fica de fora por vazar o rótulo.
- **Alternativas consideradas:** Spark MLlib, visto em aula, que treina em paralelo, mas não reproduz a divisão e o modelo exigidos.
- **Por que a escolha:** o enunciado fixa `train_test_split` e `DecisionTreeClassifier` do scikit-learn. 200 mil: 5,2 s; 5 milhões: 196 s, com pico de 2,5 GB.
- **Limitações e riscos:** treina em uma máquina, com tudo em memória. O modelo não supera a linha de base em volume maior (veja `analise.md`).
- **O que mudaria em outro cenário:** com dados além da memória, usaríamos MLlib; com sinal real, limitaríamos a profundidade e avaliaríamos F1 e AUC.

## NLP
- **Problema:** contar tokens e classificar o sentimento das reviews por léxico.
- **Escolha:** DataFrame do Spark com uma UDF que usa `str.split()` e conta ocorrências nos dois léxicos.
- **Alternativas consideradas:** Python puro; funções nativas do Spark (`split`), que tratam espaços de forma diferente de `str.split()`; ou um modelo treinado.
- **Por que a escolha:** processa em paralelo e mantém exatamente a definição de token do enunciado. 50 mil reviews: 12,0 s; 1,25 milhão: 39 s.
- **Limitações e riscos:** a UDF em Python é mais lenta que funções nativas e a saída é reunida no *driver*. O léxico não entende negação nem ironia.
- **O que mudaria em outro cenário:** com texto real, treinaríamos um classificador; com volume muito alto, usaríamos *pandas UDF* ou funções nativas.

## DW
- **Problema:** selecionar as 5 categorias de maior receita.
- **Escolha:** Spark SQL com a função de janela `ROW_NUMBER` ordenada por receita decrescente e categoria.
- **Alternativas consideradas:** ordenar em Python, que seria imediato; `RANK`, que repetiria posições em empates.
- **Por que a escolha:** é a operação típica de consulta analítica sobre uma tabela agregada, e `ROW_NUMBER` aplica o desempate pedido.
- **Limitações e riscos:** a entrada tem no máximo 5 linhas: o Spark custa cerca de 10 s para um problema trivial. A janela sem partição usa uma única tarefa.
- **O que mudaria em outro cenário:** em um DW real, o ranking seria uma consulta sobre o modelo dimensional, particionada por período.

## visualização
- **Problema:** calcular a participação de cada categoria e produzir gráficos.
- **Escolha:** o estágio usa Python (`csv`, soma em `Decimal`) e grava o CSV; os PNGs são gerados no host por `scripts/graficos.py` com matplotlib. Barras horizontais para comparar categorias e etapas do funil.
- **Alternativas consideradas:** fazer o cálculo no Spark; incluir matplotlib na imagem; usar uma ferramenta de BI como o Superset.
- **Por que a escolha:** o estágio executa em 0,2 s para até 5 linhas, e a imagem segue as versões pedidas.
- **Limitações e riscos:** os gráficos são estáticos e exigem um passo manual fora da imagem.
- **O que mudaria em outro cenário:** com usuários de negócio explorando dados, usaríamos um painel de BI com filtros sobre a gold.

## pipeline integrado
- **Problema:** executar os estágios a partir do diretório bruto e consolidar o resumo.
- **Escolha:** orquestração em Python que chama a função de cada estágio, com saídas intermediárias em diretório temporário e uma única sessão Spark.
- **Alternativas consideradas:** chamar o `run.sh` como subprocesso para cada estágio; um orquestrador como o Airflow.
- **Por que a escolha:** reaproveita as regras sem duplicar e paga a partida do Spark uma vez: 25,4 s na amostra, contra 66,6 s somando os 9 estágios isolados.
- **Limitações e riscos:** sem retomada: uma falha interrompe tudo. As etapas rodam em sequência.
- **O que mudaria em outro cenário:** com agendamento, dependências e reprocessamento parcial, usaríamos um orquestrador.

## api
- **Problema:** servir os resultados por HTTP, com requisições concorrentes, sem rede externa.
- **Escolha:** `ThreadingHTTPServer` da biblioteca padrão, com uma *thread* por requisição, respostas montadas na partida e *timeout* de 10 s para clientes parados.
- **Alternativas consideradas:** Flask ou FastAPI, que não estão em `requirements.txt`; um servidor de uma única *thread*.
- **Por que a escolha:** não adiciona dependências, os dados são pequenos e fixos, e a partida levou 0,11 s. O teste faz 100 requisições em 20 *threads* com um cliente lento conectado.
- **Limitações e riscos:** sem autenticação, TLS, limite de *threads* ou recarga de dados.
- **O que mudaria em outro cenário:** exposta à internet ou com muito tráfego, usaríamos um servidor de aplicação atrás de um proxy com autenticação.

## Nuvem (AWS)

Código escrito e validado sem AWS (`fmt`, `validate`, execução local do job) e
executado no Learner Lab em 06/12/2026; os custos e tempos estão em
[`../aws-lab/nuvem.md`](../aws-lab/nuvem.md).

### Alternativa ao bucket bloqueado
- **Problema:** o `aws_s3_bucket` é bloqueado por SCP e o bucket precisa ser privado e removido no `destroy`.
- **Escolha:** `aws_cloudformation_stack` com o bucket, mais um `terraform_data` que o esvazia com a AWS CLI antes de a stack ser removida.
- **Alternativas consideradas:** criar o bucket à mão pela CLI, fora do Terraform; usar um bucket já existente no Lab.
- **Por que a escolha:** mantém a criação e a remoção no ciclo do Terraform e declara no template o bloqueio de acesso público e a criptografia.
- **Limitações e riscos:** o `destroy` depende da AWS CLI na máquina; a solução foi confirmada no Lab (`apply` e `destroy` sem erro).
- **O que mudaria em outro cenário:** sem a SCP, usaríamos `aws_s3_bucket` com `force_destroy`.

### Camadas raw, silver e gold
- **Problema:** partir de arquivos brutos e chegar a tabelas confiáveis para consulta.
- **Escolha:** `raw` guarda os arquivos sem alteração (permite reprocessar); `silver` guarda Parquet tipado e validado, com quarentena; `gold` guarda tabelas prontas para perguntas de negócio.
- **Alternativas consideradas:** transformar direto de `raw` para as tabelas finais.
- **Por que a escolha:** separa o que chegou, o que é válido e o que responde a perguntas, e permite saber por que cada registro foi rejeitado.
- **Limitações e riscos:** os dados são armazenados mais de uma vez.
- **O que mudaria em outro cenário:** com cargas incrementais, as camadas teriam partição por data de chegada.

### Regras da silver
- **Problema:** impedir que registros inválidos ou duplicados cheguem à receita.
- **Escolha:** ler tudo como texto (números entre aspas são aceitos), rejeitar ids vazios, atribuir o primeiro motivo violado, deduplicar só entre aprovados (produtos pelo id convertido) e conferir `silver + quarentena = raw`, com o raw contado antes da classificação (veja `../aws-lab/REGRAS_SILVER.md`).
- **Alternativas consideradas:** deixar o Spark converter os tipos, transformando inválidos em nulos; descartar rejeitados sem registro.
- **Por que a escolha:** um valor inválido fica visível com a linha original, e nenhuma linha some sem explicação.
- **Limitações e riscos:** o job conta e persiste os dados a mais; um produto rejeitado leva junto seus eventos e reviews.
- **O que mudaria em outro cenário:** em produção, a taxa de quarentena teria alarme e reprocessamento.

### Tabelas gold
- **Problema:** responder a faturamento e funil e comparar organizações físicas.
- **Escolha:** `receita_por_categoria`, `funil_categoria_mes` e a tabela de eventos com categoria em duas organizações, sem `user_id`.
- **Alternativas consideradas:** agregar por usuário.
- **Por que a escolha:** respondem às perguntas do planejamento; a faixa de usuários é fixa em 50 e o `user_id` é dado pessoal desnecessário aqui.
- **Limitações e riscos:** perguntas por usuário não são respondidas pela gold; os eventos são gravados duas vezes.
- **O que mudaria em outro cenário:** em produção manteríamos só a tabela particionada.

### Tipo e número de workers
- **Problema:** processar cerca de 624 MiB de eventos gastando pouco crédito.
- **Escolha:** 2 workers `G.1X`, sem repetição automática e com limite de 30 minutos.
- **Alternativas consideradas:** 4 ou mais workers; `G.2X`.
- **Por que a escolha:** é o mínimo do Glue e o volume cabe com folga; localmente 5 milhões de eventos levaram 223 s em 16 núcleos, com heap de 4 GB (com 1 GB, o padrão, faltou memória).
- **Limitações e riscos:** só um executor, portanto pouco paralelismo; no Glue, 5 milhões de eventos levaram 193 s (386 DPU-segundos).
- **O que mudaria em outro cenário:** com 1 TB por base, a estimativa usa 50 workers `G.2X` e mais partições de *shuffle*.

### Organização física no Athena
- **Problema:** reduzir o volume lido em consultas por período.
- **Escolha:** comparar a tabela de eventos sem partição com a particionada por mês, com um alvo do crawler para cada.
- **Alternativas consideradas:** particionar por dia (cerca de 3.500 partições pequenas) ou comparar Parquet com CSV.
- **Por que a escolha:** o filtro por mês é o corte natural do funil. Localmente, com 5 milhões de eventos, um mês lê 99,2% menos bytes de coluna.
- **Limitações e riscos:** não ajuda consultas sobre todo o histórico; no Athena, um mês leu 217.921 bytes na tabela particionada contra 28.770.326 na sem partição (99,2% menos).
- **O que mudaria em outro cenário:** com consultas por produto ou categoria, avaliaríamos ordenação ou outra chave de partição.

### Job local e Glue
- **Problema:** avaliar a lógica sem AWS e rodar o mesmo código no Glue.
- **Escolha:** um único script só com PySpark, caminhos por argumento e argumentos extras ignorados.
- **Alternativas consideradas:** `GlueContext` com o `awsglue` simulado localmente.
- **Por que a escolha:** o container não tem a biblioteca do Glue, e assim o teste local exercita o mesmo código.
- **Limitações e riscos:** não usa *bookmarks* nem *DynamicFrames*; o teste local não valida permissões, S3 nem o Spark 3.3.
- **O que mudaria em outro cenário:** com cargas incrementais, usaríamos *job bookmarks*.

### Dashboard em tempo real (evolução não implementada)
- **Problema:** se os gráficos precisassem acompanhar os eventos ao vivo, o pipeline em lote (`raw` → `silver` → `gold` → Athena) não bastaria: o dado só aparece depois de cada execução do job.
- **Escolha:** não implementar. O enunciado pede o estágio `stream` com consumo em fluxo (atendido com Spark Structured Streaming localmente), arquivos enviados sem alteração para `raw/` e 2 gráficos estáticos em `visualizacao.md`. Nenhum item exige atualização ao vivo.
- **Alternativas consideradas:** Kafka (ou Kinesis) alimentando um job de streaming e um armazenamento de leitura rápida para o dashboard.
- **Por que a escolha:** o escopo pedido é atendido em lote; a origem é um gerador de arquivos, sem produtor de eventos real; um job de streaming fica ligado 24 h e consome crédito, o que conflita com a regra de destruir os recursos logo após o uso no Learner Lab.
- **Limitações e riscos:** o dado do Athena tem a defasagem da última execução do job; não há janelas, *watermark* nem tolerância a atraso na nuvem.
- **O que mudaria em outro cenário:** com necessidade de resposta em segundos, a arquitetura ganharia (1) um broker antes do `raw/`, (2) um job de streaming com janelas e *watermark* gravando agregados incrementais, (3) um armazenamento de leitura rápida (por exemplo DynamoDB ou OpenSearch) consultado por uma API, com o dashboard atualizando por consulta periódica ou WebSocket. O lote continuaria existindo para o histórico e a reconciliação (arquitetura lambda).
