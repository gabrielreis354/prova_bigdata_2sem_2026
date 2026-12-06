# Planejamento: plataforma de dados da MercadoFacil

Documento escrito antes da implementação. As seções 1 a 5 e 6 a 7 são o plano; a
seção 5.1 e a revisão final foram acrescentadas depois da execução no Learner Lab
(06/12/2026) e descrevem o que foi feito e medido. O que mudou em relação ao plano
está na tabela da seção final.

## 1. Problema de negócio

A MercadoFacil é um marketplace de e-commerce que registra a navegação e as
compras dos usuários, mantém um catálogo de produtos e recebe avaliações em
texto. Esses dados estão em arquivos brutos, em formatos diferentes, e não há
um caminho confiável entre eles e uma decisão de negócio.

O projeto constrói esse caminho, da ingestão ao consumo, para responder:

1. Quanto cada categoria fatura e quais são as principais?
2. Quais usuários compram e quanto gastam?
3. Como se comporta o funil `view` → `add_to_cart` → `purchase`?
4. O que o texto das avaliações indica sobre a satisfação, e isso concorda com a nota?
5. É possível prever, a partir do evento, se ele é uma compra?

## 2. Objetivos mensuráveis

| # | Objetivo | Como medir |
|---|---|---|
| O1 | Os 11 estágios executam no container, sem rede e sem credenciais | Cada `./run.sh <estagio>` termina com código 0 e grava a saída no formato do contrato |
| O2 | Falhas são visíveis | Estágio desconhecido ou entrada inexistente retorna código diferente de 0 |
| O3 | As regras de negócio são verificáveis | Cada estágio tem teste próprio, incluindo o *round-trip* do catálogo e os endpoints da API |
| O4 | A API fica disponível rapidamente | `GET /health` responde em até 30 segundos após a partida |
| O5 | Nenhum registro some no tratamento | Para cada base tratada: linhas em silver + linhas em quarentena = linhas em raw |
| O6 | Local e nuvem aplicam a mesma regra de receita | Sobre o mesmo volume pequeno, a gold de receita por categoria é igual à saída do estágio `sql` |
| O7 | O pipeline processa a escala | Glue Job em `SUCCEEDED` com 5 milhões de eventos, com o tempo de execução registrado |
| O8 | A organização física reduz o custo de consulta | Meta: consulta de um mês na tabela particionada escaneia pelo menos 80% menos dados que na tabela sem partição |
| O9 | O modelo é avaliado com honestidade | Acurácia reportada ao lado de uma linha de base |
| O10 | Nada fica ligado sem uso | `terraform destroy` concluído ao fim de cada sessão no Learner Lab |

## 3. Dados e fontes

A única fonte é o gerador determinístico `gerar_dados.py` (seed 42). Os dados
são sintéticos. A amostra em `data/amostra/` e o gerador não serão alterados.

| Base | Arquivos | Campos | Amostra | Escala (padrão) |
|---|---|---|---|---|
| Eventos | `events.jsonl`, `events.parquet` | `event_id`, `user_id`, `product_id`, `event_type`, `price`, `ts` | 60 linhas | 5.000.000 |
| Produtos | `products.json`, `products.parquet`, `titles.txt` | `product_id`, `category`, `brand`, `price`, `title` | 10 produtos | 250.000 |
| Reviews | `reviews.jsonl` | `review_id`, `product_id`, `rating`, `text` | 15 linhas | 1.250.000 |
| Features | `features.parquet` | `event_id`, `price`, `price_ratio`, `event_type_idx`, `user_bucket`, `converteu` | 60 linhas | 5.000.000 |

Os volumes em escala são os calculados pelas regras do gerador. O que já se
observa nos dados e afeta o projeto:

- Na amostra há 40 `view`, 14 `add_to_cart` e 6 `purchase`, de 39 usuários.
- Os 10 produtos da amostra cobrem só 3 das 5 categorias (`eletronicos`,
  `livros` e `moda`), então o ranking das 5 maiores terá 3 linhas.
- O `events.jsonl` em escala deve ter cerca de 624 MiB. A linha cresce de 129
  bytes na amostra para cerca de 131, porque o `product_id` passa de 4 para até
  6 dígitos. A estimativa mede a largura dos demais campos em 200 mil eventos
  gerados e calcula a dos 250 mil produtos.
- O gerador sorteia `user_id` em uma faixa fixa de 50 usuários, mesmo em escala.
- Há um evento a cada 60 segundos a partir de 01/01/2024. Em escala, o período
  cobre cerca de 9,5 anos.
- As reviews saem de um vocabulário fixo de 9 frases, o que limita qualquer
  conclusão sobre linguagem.
- O gerador não produz registros inválidos nem duplicados.

## 4. Ferramentas de Big Data

| Ferramenta | Uso no projeto | Por quê |
|---|---|---|
| Docker | Ambiente local de execução | A correção constrói a imagem e executa sem rede; Python 3.10 e JDK 17 ficam fixados |
| PySpark 3.5.1, RDD | `wordcount` e `rdd` | Deixa explícitas as etapas de map, shuffle e reduce sobre dados particionados |
| PySpark, DataFrames e Spark SQL | `sql`, `nlp`, `dw` | Dados com esquema; o otimizador cuida do join entre eventos e produtos |
| Python (`csv` e `decimal`) | `viz` | A entrada tem no máximo 5 linhas; calcular a participação não justifica subir o Spark |
| Orquestração em Python | `pipeline` | Chama o código dos outros estágios, com saídas intermediárias em diretório temporário |
| Spark Structured Streaming | `stream` | Consome `events.jsonl` como fluxo, em micro-lotes, sem exigir um broker rodando |
| Modelo de documento em processo | `nosql` | O catálogo é um conjunto de documentos pequenos; a contagem por categoria é uma agregação por grupo |
| scikit-learn 1.4.2 | `ml` | O enunciado fixa a divisão e o modelo |
| Biblioteca padrão de HTTP | `api` | Servidor concorrente sem dependência fora do `requirements.txt` |
| pytest e hypothesis | Testes | O *hypothesis* testa a propriedade do *round-trip* com muitos catálogos gerados |
| matplotlib | Gráficos de `visualizacao.md` | Script executado no host, fora da imagem, a partir dos resultados (CSV e JSON); dependências em arquivo separado |
| Terraform (provider `aws` 5.31.0) | Infraestrutura na nuvem | Recriação e remoção por comandos |
| S3 | Camadas raw, silver, quarentena e gold | Armazenamento de objetos separado do processamento |
| AWS Glue 4.0 (Spark 3.3) | Job PySpark | Spark gerenciado, ligado só durante a execução |
| Glue Crawler e Data Catalog | Metadados das tabelas | Permitem consultar os arquivos por SQL |
| Amazon Athena | Consulta da gold | SQL sobre o S3 sem servidor, com o volume escaneado visível |

**Localmente, a abordagem é enxuta.** Os arquivos de `data/amostra/` são
pequenos, então um único container basta para testar a lógica. **O Kafka é uma
evolução condicional para a escala em nuvem:** só entra se fizer sentido para o
fluxo e se o Learner Lab oferecer uma opção viável (o serviço gerenciado pode
não estar liberado e consome crédito enquanto ligado). Caso contrário, fica
documentado como arquitetura futura. A alternativa descartada para o ambiente
local foi rodar Kafka e MongoDB dentro da imagem: mais próxima dos laboratórios,
porém mais pesada, lenta para iniciar e sujeita a falhas na correção.

## 5. Arquitetura

![Arquitetura da plataforma de dados da MercadoFacil](img/arquitetura.png)

Arquivo editável: [`img/arquitetura.excalidraw`](img/arquitetura.excalidraw).

### Camadas e fluxo

| Camada | Local (container) | Nuvem (Learner Lab) |
|---|---|---|
| Origem | `gerar_dados.py`, modo amostra | `gerar_dados.py`, modo escala (gerado localmente e enviado) |
| Ingestão | `stream` | Upload para `raw/` |
| Armazenamento | `data/amostra/` e saídas em disco | S3: `raw/`, `silver/`, `quarentena/`, `gold/` |
| Processamento | `wordcount`, `rdd`, `sql`, `nosql` | Glue Job |
| Análise | `nlp`, `ml`, `dw`, `viz` (gráficos gerados no host) | Tabelas gold e consultas no Athena |
| Integração e consumo | `pipeline` e `api` | Data Catalog e Athena |

### Decisões de desenho

- **Dois ambientes, uma regra.** O local valida a lógica sem AWS; a nuvem
  aplica a mesma regra de receita em escala.
- **Um job, dois ambientes.** O Glue oferece a biblioteca `awsglue`, a
  `LabRole`, o acesso ao S3 e o catálogo, que não existem no container. Por isso
  o job usa só PySpark e recebe os caminhos de entrada e saída por argumento,
  ignorando os argumentos extras do Glue. O Glue 4.0 usa Spark 3.3 e o
  container usa 3.5.1, então o job se limita a recursos presentes na 3.3. O
  teste local não valida permissões nem o acesso ao S3.
- **Estágios independentes.** `wordcount`, `stream`, `nosql`, `rdd`, `sql`,
  `nlp` e `ml` leem cada um o seu arquivo. A única cadeia é `sql` → `dw` →
  `viz`. O `pipeline` lê o diretório bruto, reaproveita o código dos estágios e
  grava apenas o `pipeline_summary.json`.
- **API somente de leitura.** Ela carrega na partida quatro arquivos de um mesmo
  diretório: `revenue_by_category.csv` (`sql`), `top_categories.csv` (`dw`),
  `dashboard_dataset.csv` (`viz`) e `pipeline_summary.json` (`pipeline`). Quem
  executa reúne os quatro, apontando o `--output` desses estágios para o mesmo
  diretório. O comando ficará documentado em `api.md`.
- **Gráficos fora da imagem.** O estágio `viz` só grava o CSV. Os PNGs são
  gerados no host, por um script separado.
- **`raw`** guarda os arquivos sem alteração, para permitir reprocessar.
- **`silver`** guarda Parquet tipado e validado: tipos, nulos, duplicatas por
  `event_id`, `event_type` fora do domínio e preços inválidos. O que for
  rejeitado vai para a **quarentena**, com o motivo.
- **`gold`** guarda tabelas prontas para consulta: receita por categoria, funil
  de conversão por categoria e mês e a tabela de eventos com a categoria do
  produto, gravada em duas organizações.
- **Quarentena testada localmente.** Como o gerador não produz dados inválidos,
  os testes criam registros inválidos; o `raw` em escala não é adulterado.
- **Comparação no Athena.** A tabela de eventos da gold é gravada sem partição
  (`gold/eventos_sem_particao/`) e particionada por mês
  (`gold/eventos_por_mes/`). O crawler aponta para a gold, com um alvo por
  tabela, para registrar cada uma separadamente e reconhecer as partições. O
  custo é armazenar os eventos duas vezes na gold. Por dia seriam cerca de 3.500
  partições pequenas.
- **Bucket via CloudFormation.** O `aws_s3_bucket` é bloqueado por uma SCP do
  Lab. A alternativa planejada é criar o bucket por uma stack CloudFormation
  gerenciada pelo Terraform, esvaziando-o antes do `destroy`. **Validada no Lab:** a
  stack foi criada em 28 s e removida no `destroy`, sem erro.
- **IAM.** Usa a `LabRole` por ARN; nenhuma role ou política é criada.

## 5.1 Arquitetura em detalhe: o que cada tecnologia faz e por quê

Esta seção explica a plataforma para quem não acompanhou o projeto. A ideia é
simples: **os dados chegam crus, são limpos e validados, viram tabelas prontas e
só então são consultados**. O mesmo raciocínio vale no computador (para testar a
lógica) e na nuvem (para rodar em escala).

### O caminho do dado, etapa a etapa

| # | Etapa | Onde fica | Tecnologia | O que acontece | Por que assim |
|---|---|---|---|---|---|
| 1 | Geração | máquina local | `gerar_dados.py` (Python) | Cria eventos, produtos e reviews; em escala, 5 milhões de eventos (cerca de 938 MiB no total) | Não há fonte real; o gerador é fornecido e não é alterado |
| 2 | Envio | `s3://<bucket>/raw/` | AWS CLI e S3 | Os arquivos sobem **sem nenhuma alteração** | Guardar o original permite reprocessar se uma regra mudar |
| 3 | Limpeza e validação | `silver/` e `quarentena/` | Glue 4.0 (PySpark) e Parquet | Converte tipos, remove duplicatas e valida domínio e preço. O registro bom vai para `silver`; o ruim vai para `quarentena`, com o motivo | Parquet é colunar, compacto e tem tipos; a quarentena evita perder dado ruim sem explicação |
| 4 | Conferência | logs do job | PySpark | Confere `raw = silver + quarentena` e falha se a conta não fechar | Um erro silencioso em uma junção poderia perder ou duplicar linhas sem ninguém perceber |
| 5 | Agregação | `gold/` | Glue 4.0 (PySpark) | Gera receita por categoria, funil por categoria e mês e os eventos em duas organizações (sem partição e particionada por mês) | A gold já está pronta para o consumo, sem `user_id` |
| 6 | Catálogo | Glue Data Catalog | Glue Crawler | Lê a gold e registra 4 tabelas, com esquema e partições | O Athena precisa do catálogo para saber o que há em cada pasta |
| 7 | Consulta | tabelas do catálogo | Athena (SQL) | Responde as perguntas de negócio e informa os bytes lidos | Sem servidor para manter; o custo é proporcional ao que se lê |

### Papel de cada tecnologia

- **Docker.** Reproduz o ambiente (Python 3.10, JDK 17, PySpark) em qualquer
  máquina e executa sem rede. Foi onde toda a lógica foi testada antes da AWS.
- **PySpark.** Processa em paralelo. O mesmo `job.py` roda no container e no
  Glue, o que evita ter uma versão para testar e outra para a nuvem.
- **Terraform.** Descreve a infraestrutura em arquivos. Com um `apply` ela é criada
  e com um `destroy` é removida, o que evita recursos esquecidos gastando crédito.
- **S3.** Armazena as camadas. Fica separado do processamento: o Glue liga, lê,
  escreve e desliga, e os dados continuam no S3.
- **Parquet.** Formato colunar. Uma consulta lê só as colunas de que precisa.
- **Glue.** Spark gerenciado, cobrado só enquanto roda (2 workers `G.1X`, 193 s
  para 5 milhões de eventos).
- **Crawler e Data Catalog.** Transformam pastas de arquivos em tabelas.
- **Athena.** Consulta as tabelas por SQL. A partição por mês faz uma consulta de
  um mês ler 217.921 bytes em vez de 28.770.326.

### Ciclo de vida: de arquivo cru a informação

1. **Dado bruto:** texto sem garantia, como chegou da origem (`raw`).
2. **Dado confiável:** tipado, sem duplicatas e dentro do domínio (`silver`); o
   que não passou fica à parte, explicado (`quarentena`).
3. **Dado útil:** agregado e organizado para a pergunta de negócio (`gold`).
4. **Dado descoberto:** registrado no catálogo, com esquema e partições.
5. **Informação:** o resultado de uma consulta SQL, como a receita por
   categoria (`casa`: 25.766.547,13), igual ao calculado localmente.

### Resultado da execução no Learner Lab (06/12/2026)

| Item | Resultado |
|---|---|
| Recursos criados e removidos | 6 (`apply` e `destroy` sem erro) |
| Volume em `raw/` | 938,7 MiB em 7 arquivos |
| Job com 5 milhões de eventos | `SUCCEEDED` em 193 s; `silver = raw` e quarentena vazia nas três bases |
| Consulta de um mês no Athena | 28.770.326 bytes (sem partição) contra 217.921 (particionada) |

### O que ficou de fora e por quê

- **Kafka e outros serviços de streaming.** O enunciado pede o estágio `stream`
  com consumo em fluxo, atendido com Spark Structured Streaming localmente, e pede
  que os arquivos sejam enviados sem alteração ao `raw/`. Nada exige ingestão
  contínua. Um serviço de streaming também fica ligado o tempo todo e consome
  crédito, o que conflita com a regra de destruir os recursos após o uso.
- **Dashboard em tempo real.** Os gráficos pedidos são estáticos
  (`visualizacao.md`, gerados com matplotlib a partir do estágio `viz`). Para
  atualizá-los ao vivo seria preciso um broker, um job de streaming com janelas,
  um armazenamento de leitura rápida e uma API; o Athena, que consulta arquivos
  no S3, não serve a essa função. O desenho está em `DECISOES.md`.
- **Bônus.** O README prevê um serviço extra, apenas se o *AWS Details* do Lab
  mostrar um ativo. Nenhum foi incluído.

## 6. Riscos

| Fase | Risco | Mitigação |
|---|---|---|
| Ambiente | A imagem não construir ou divergir das versões pedidas, e nada pontuar | Construir do zero e testar com a rede desligada desde o início |
| Geração dos dados | O gerador monta tudo em memória e a máquina tem 7,6 GB de RAM no WSL | Medir com volumes crescentes; se faltar memória, ajustar o limite do WSL |
| Ingestão | O estágio de streaming virar um lote disfarçado | Usar a API de streaming e processar mais de um micro-lote |
| Tratamento | Erro de arredondamento na soma de valores | Somar com tipo decimal e formatar só na saída |
| Análise | O modelo ficar abaixo da linha de base, já que o tipo do evento não pode ser feature e a compra é minoria | Comparar com "nunca compra" e explicar o resultado |
| Análise | Dados sintéticos limitarem as conclusões | Declarar a limitação em `analise.md` e `fundamentos.md` |
| Nuvem | Sessão de cerca de 4 horas, credenciais que expiram e bloqueios por SCP | Validar tudo localmente antes; testar volume pequeno primeiro; confirmar serviços em *AWS Details* |
| Nuvem | Consumo de crédito por recurso esquecido | `terraform destroy` ao fim de cada sessão |
| Segurança | Credenciais ou estado do Terraform versionados | Respeitar os `.gitignore` e conferir antes de cada commit |
| Prazo | São poucos dias para as oito fases | Documentar junto com cada fase; priorizar estágios e base sem AWS; bônus e Kafka só se sobrar tempo |
| Entrega | Commits concentrados no fim ou PR com arquivos a mais | Commits por fase; branch de entrega a partir da `master` do professor |

## 7. Cronograma

A entrega final é em **09/12/2026** e tudo precisa estar pronto em
**08/12/2026**. O dia 09 fica reservado à PR de entrega e a conferências. A
ordem das fases é fixa, e cada uma só começa com a anterior concluída.

| Fase | Entregas | Critério de conclusão | Data-alvo (2026) |
|---|---|---|---|
| 0. Preparação | Fork público, `Dockerfile`, `run.sh`, início de `docs/ia/` | Imagem constrói; `run.sh` rejeita estágio e entrada inválidos | 04/12 |
| 1. Planejamento e fundamentos | `planejamento.md`, desenho, `fundamentos.md` | Documentos versionados antes do primeiro estágio | 05/12 |
| 2. Ingestão e processamento | `wordcount`, `stream`, `nosql`, `rdd`, `sql` | Saídas no formato exato, com testes e entradas em `DECISOES.md` | 05/12 |
| 3. Análise e modelagem | `ml`, `nlp`, `dw`, `viz`, modelo dimensional, gráficos | Saídas testadas; documentos de modelo e visualização prontos | 06/12 |
| 4. Integração e API | `pipeline`, `api`, `api.md` | Execução ponta a ponta no container, sem rede | 06/12 |
| 5. Nuvem sem AWS | Terraform, job, `REGRAS_SILVER.md`, execução local do job | `fmt` e `validate` aprovados; `plan` sem erros; resultado local coerente com `sql` | 07/12 |
| 6. Execução no Learner Lab | Dados em escala, job, crawler, Athena, 6 evidências | Job em `SUCCEEDED`, evidências coletadas e `destroy` concluído | 07/12, com reserva na manhã de 08/12 |
| 7. Fechamento e entrega | `analise.md`, `nuvem.md`, `DECISOES.md`, `USO_DE_IA.md`, revisão deste documento, PR de entrega | Validação em imagem construída do zero; PR somente com `entrega/<RA>.md` | 08/12; PR em 09/12 |

O `terraform plan` da fase 5 pode exigir credenciais válidas do Lab.

## Revisão ao final do projeto

O que mudou na arquitetura em relação ao planejado e por quê, após as fases
locais e a execução no Learner Lab em 06/12/2026 (resultados em
`aws-lab/nuvem.md`):

| Item planejado | O que foi feito | Motivo da mudança |
|---|---|---|
| `stream` consumindo em micro-lotes | O estágio divide o arquivo em 6 partes antes de consumir | Um arquivo único seria um só micro-lote |
| `viz` com `csv` e `decimal` | A soma usa `Decimal`; o percentual é calculado e formatado em ponto flutuante | O enunciado define o formato como `f"{x:.2f}"` sobre o valor em ponto flutuante; em empates exatos (por exemplo 0,025%), `Decimal` arredondaria diferente (0,02 contra 0,03). A soma continua em `Decimal`, onde não há esse risco |
| Estimativa de 624 MiB para o `events.jsonl` em escala | Confirmada: 653.947.457 bytes | Sem mudança |
| Risco de falta de memória na geração | Eventos e títulos em escala geraram com pico de 3,3 GB | Gerar todos os formatos passou de 5,6 GB e falhou no `features.parquet`, gerado à parte por `aws-lab/scripts/gerar_features.py` |
| Modelo abaixo da linha de base | Confirmado com 200 mil eventos (0,8127 contra 0,9008) e com 5 milhões (0,8112 contra 0,9000) | Os dados não têm sinal preditivo |
| Silver valida `product_id` inexistente nos eventos | As reviews passaram a seguir a mesma regra | Uma review sem produto não serve a nenhuma análise por produto |
| Bucket via CloudFormation | Implementado, com um `terraform_data` que esvazia o bucket; confirmado no Lab (`apply` e `destroy` sem erro) | O CloudFormation não apaga bucket com objetos |
| Execução da nuvem por comandos documentados | Um script por passo, com trava de identidade e região e códigos de saída distintos para falha e falta de conexão | Internet instável e sessão do Lab com tempo limitado |
| Comparação no Athena (meta O8: 80% menos dados lidos) | Estimativa local pelos metadados do Parquet: 99,2% menos com 5 milhões de eventos; o Athena mediu 28.770.326 bytes sem partição contra 217.921 particionada (99,2% menos) | Só o Athena mede o volume escaneado |
| API somente com os erros 404 e 405 | Erros do próprio servidor HTTP também respondem em JSON | O contrato pede respostas em JSON |
| Desenho de arquitetura planejado | Atualizados o envio (`enviar.sh`), o crawler com 4 alvos e os scripts | Refletir o que foi implementado |
| Job local com a configuração padrão do Spark | Com 5 milhões foi preciso reservar 4 GB de heap | Com 1 GB o job termina com `OutOfMemoryError` |
| Conferência `silver + quarentena = raw` (O5) | O raw passou a ser contado antes da classificação, e produtos são deduplicados pelo id convertido | Uma revisão mostrou que um id escrito de duas formas duplicava eventos e receita sem a conferência notar |
| Tempo do job na nuvem estimado a partir do local | No Glue, 5 milhões de eventos levaram 193 s e 386 DPU-segundos; a extrapolação para 1 TB passou a partir daí, de US$ 1.930 para cerca de US$ 918 por mês | O Glue foi mais rápido que o notebook de 16 núcleos |
| Kafka como evolução condicional | Não usado; o dataset foi enviado ao `raw/` e a análise fica em `DECISOES.md` | O enunciado não exige ingestão contínua e um serviço de streaming consome crédito ligado |
