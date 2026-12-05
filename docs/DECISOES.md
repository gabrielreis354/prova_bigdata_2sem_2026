## Arquitetura geral

Decisões tomadas no planejamento, antes da implementação. O desenho está em
[`planejamento.md`](planejamento.md). Os argumentos serão revisados com
medições à medida que os estágios forem implementados.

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

### Outras decisões de planejamento

Ainda não validadas. Cada uma será detalhada na entrada correspondente abaixo.

| Decisão | Escolha planejada | Alternativa | Motivo |
|---|---|---|---|
| Bucket S3 | Stack CloudFormation gerenciada pelo Terraform | `aws_s3_bucket` | O recurso nativo é bloqueado por SCP no Lab |
| Camadas | `raw`, `silver` com quarentena e `gold` | Transformar direto de `raw` para as tabelas finais | Permite reprocessar e saber por que um registro foi rejeitado |
| Tabelas gold | Receita por categoria e funil de conversão por categoria e mês | Agregar por usuário | Respondem às perguntas de faturamento e funil; a faixa de usuários é fixa em 50 |
| Organização no Athena | Comparar eventos sem partição e particionados por mês | Particionar por dia | Cerca de 9,5 anos de dados dariam cerca de 3.500 partições pequenas por dia |
| Gráficos | `matplotlib` em dependências separadas | Incluir no `requirements.txt` | O ambiente de correção deve seguir as versões pedidas |

---

## wordcount
- **Problema:**
- **Escolha:**
- **Alternativas consideradas:**
- **Por que a escolha:**
- **Limitações e riscos:**
- **O que mudaria em outro cenário:**

## stream
(mesmos campos)

## NoSQL
(mesmos campos)

## RDD
(mesmos campos)

## SQL
(mesmos campos)

## ML
(mesmos campos)

## NLP
(mesmos campos)

## DW
(mesmos campos)

## visualização
(mesmos campos)

## pipeline integrado
(mesmos campos)

## api
(mesmos campos)

## Nuvem (AWS)
Uma entrada para cada decisão abaixo, com os mesmos campos:
- Alternativa ao recurso bloqueado para criar o bucket
- Definição e propósito de cada camada (`raw`, `silver`, `gold`)
- Regras de validação da silver e tratamento dos rejeitados
- Escolha das tabelas gold
- Tipo e número de workers do job
- Organização física dos dados comparada no Athena
