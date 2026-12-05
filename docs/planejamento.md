# Planejamento: plataforma de dados da MercadoFacil

Documento escrito antes da implementação. Tudo o que está aqui é plano: o que
mudar durante a execução será registrado na seção final.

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
  gerenciada pelo Terraform, esvaziando-o antes do `destroy`. **Ainda precisa
  ser validada no Lab.**
- **IAM.** Usa a `LabRole` por ARN; nenhuma role ou política é criada.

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

A preencher ao concluir: o que mudou na arquitetura em relação ao planejado e
por quê.

Parcial, após as fases locais e a preparação da nuvem sem AWS (a execução no
Learner Lab ainda não foi feita):

| Item planejado | O que foi feito | Motivo da mudança |
|---|---|---|
| `stream` consumindo em micro-lotes | O estágio divide o arquivo em 6 partes antes de consumir | Um arquivo único seria um só micro-lote |
| `viz` com `csv` e `decimal` | A soma usa `Decimal`; o percentual é calculado e formatado em ponto flutuante | Seguir a formatação definida no enunciado |
| Estimativa de 624 MiB para o `events.jsonl` em escala | Confirmada: 653.947.457 bytes | Sem mudança |
| Risco de falta de memória na geração | Eventos e títulos em escala geraram com pico de 3,3 GB | Os demais formatos em escala ainda não foram medidos |
| Modelo abaixo da linha de base | Confirmado com 200 mil eventos (0,8127 contra 0,9008) | Os dados não têm sinal preditivo |
| Silver valida `product_id` inexistente nos eventos | As reviews passaram a seguir a mesma regra | Uma review sem produto não serve a nenhuma análise por produto |
| Bucket via CloudFormation | Implementado, com um `terraform_data` que esvazia o bucket; falta confirmar no Lab | O CloudFormation não apaga bucket com objetos |
| Execução da nuvem por comandos documentados | Um script por passo, com trava de identidade e região e códigos de saída distintos para falha e falta de conexão | Internet instável e sessão do Lab com tempo limitado |
| Comparação no Athena (meta O8: 80% menos dados lidos) | Estimativa local pelos metadados do Parquet: 96% menos com 1 milhão de eventos; Athena pendente | Só o Athena mede o volume escaneado |
| API somente com os erros 404 e 405 | Erros do próprio servidor HTTP também respondem em JSON | O contrato pede respostas em JSON |
| Desenho de arquitetura planejado | Atualizados o envio (`enviar.sh`), o crawler com 4 alvos e os scripts | Refletir o que foi implementado |
