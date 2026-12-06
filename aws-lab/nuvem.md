# Nuvem: AWS Academy Learner Lab (`us-east-1`)

> **Situação:** concluída em 06/12/2026. Infraestrutura, job e scripts validados
> localmente (`terraform fmt -check` e `validate` aprovados, job testado) e
> executados no Learner Lab: `plan` (6 a criar), `apply`, job com 200 mil e com 5
> milhões de eventos, crawler, consultas no Athena e `destroy`, com 6 evidências
> em `aws-lab/evidencias/`.

## 1. Reprodução

### Pré-requisitos

Docker, Terraform (1.4 ou mais novo) e AWS CLI na máquina. As credenciais de
**AWS Details → Show** vão em `~/.aws/credentials` e expiram a cada sessão; nunca
no repositório. A região deve ser `us-east-1` (`export AWS_REGION=us-east-1`).
Como alternativa, um arquivo `aws-creds.sh`, ignorado pelo git e usado com
`source` (modelo em [`ROTEIRO_SESSAO.md`](ROTEIRO_SESSAO.md)).

Os scripts que acessam a AWS abortam se a identidade for `root`, se não for a
sessão do Lab (`voclabs` ou `LabRole`) ou se a região for outra.

### Memória para gerar o volume completo

Em um WSL com 7,6 GB, o `gerar_dados.py` com 5 milhões foi encerrado por falta de
memória (pico de 5,6 GB) na última etapa, o `features.parquet`, com os outros seis
arquivos já gravados. Nesse caso, **confira a data do `features.parquet`** (pode
ter sobrado de outra execução) e gere-o à parte, o que levou cerca de 9 minutos:

```bash
docker run --rm --network none -v "$PWD":/app -w /app mercadofacil \
  python aws-lab/scripts/gerar_features.py 5000000 aws-lab/data/escala
```

O script chama as funções do próprio gerador, sem alterá-lo. Com 200 mil eventos,
o arquivo foi idêntico, byte a byte, ao do gerador.

### Códigos de saída dos scripts

| Código | Significado | O que fazer |
|---|---|---|
| 0 | sucesso | seguir |
| 1 | o passo falhou (job, crawler, consulta, `destroy`) | ler a mensagem e corrigir |
| 2 | não foi possível falar com a AWS (rede ou credenciais) | restabelecer e repetir; o job pode continuar rodando |
| 3 | trava de segurança ou pré-requisito ausente | ajustar o ambiente |

### Passos, da raiz do repositório

```bash
docker build -t mercadofacil .

# sem AWS: volume pequeno (200 mil eventos cobrem o mês usado na comparação)
aws-lab/scripts/gerar.sh 200000
aws-lab/scripts/job_local.sh

# configuração, uma vez
cp aws-lab/infra/terraform.tfvars.example aws-lab/infra/terraform.tfvars
#   preencha lab_role_arn (console do IAM → Roles → LabRole) e bucket_name

# no Learner Lab, volume pequeno
aws sts get-caller-identity
aws-lab/scripts/aplicar.sh          # init, plan e apply
aws-lab/scripts/enviar.sh           # envia para raw/ e mostra o volume
aws-lab/scripts/rodar_job.sh        # para retomar: rodar_job.sh <run-id>
aws-lab/scripts/rodar_crawler.sh
aws-lab/scripts/consultar.sh

# volume completo (5 milhões)
aws-lab/scripts/gerar.sh
aws-lab/scripts/enviar.sh
aws-lab/scripts/rodar_job.sh
aws-lab/scripts/rodar_crawler.sh
aws-lab/scripts/consultar.sh

# FIM DE CADA SESSÃO, mesmo que algo tenha falhado
aws-lab/scripts/destruir.sh
```

O `destroy` não remove os grupos de log que o Glue cria sozinho. Para conferir e
apagar:

```bash
aws logs describe-log-groups --log-group-name-prefix /aws-glue --query 'logGroups[].logGroupName'
aws logs delete-log-group --log-group-name <nome>
```

### Evidências

| # | Evidência | Comando ou tela |
|---|---|---|
| 1 | identidade | `aws sts get-caller-identity` |
| 2 | `apply` concluído | `aplicar.sh` |
| 3 | dataset em escala no S3 | final do `enviar.sh` |
| 4 | job em `SUCCEEDED` | `rodar_job.sh` e console do Glue |
| 5 | consulta no Athena | `consultar.sh` e console do Athena |
| 6 | `destroy` concluído | `destruir.sh` |

Os scripts imprimem data e hora. Mascare número da conta, chaves e tokens.

Arquivos em `aws-lab/evidencias/`:

| Arquivo | Conteúdo |
|---|---|
| `evidencia01.png` a `evidencia06.png` | as 6 evidências, com o número da conta coberto por tarja preta |
| `evidencia02b.png` | `terraform state list` e `output` às 11:23:05: complementa a evidência 2, cujo print mostra `Apply complete! 6 added` mas não a hora (o `apply` consta no console do Glue, com o job criado às 10:58:28, na evidência 4) |
| `consultas_athena_200k.txt` e `consultas_athena_5m.txt` | saída do terminal do `consultar.sh`, sem edição (as 4 consultas, resultados, bytes lidos e tempo); o filtro que cobre números de conta de 12 dígitos não encontrou nenhum |
| `log_job_cloudwatch.txt` | **não é saída bruta**: transcrição das linhas `raw=... silver=... quarentena=...` do job (os grupos de log foram removidos depois do `destroy`) |

O `terraform plan` rodou antes do `apply` (`Plan: 6 to add, 0 to change, 0 to
destroy`); o início do print da evidência 2 mostra o final dele.

### O que foi contornado por causa do Lab

| Restrição | Contorno |
|---|---|
| `aws_s3_bucket` bloqueado por SCP | stack `aws_cloudformation_stack` com o bucket (acesso público bloqueado e SSE-S3) |
| CloudFormation não apaga bucket com objetos | `terraform_data` esvazia o bucket com a AWS CLI no `destroy` |
| Não é possível criar roles ou políticas | `LabRole` informada por ARN |
| Sessão curta e credenciais temporárias | um script por passo, com retomada |

A alternativa do bucket e o envio do script por `aws_s3_object` **foram
confirmados no Lab** em 06/12/2026: o `apply` criou os 6 recursos (a stack do
bucket levou 28 s) e o `destroy` os removeu sem erro.

### Execução local medida

Versão atual do job (16 núcleos, heap de 4 GB, saída dentro do container):

| Volume | Tempo do job | Linhas |
|---|---|---|
| 1 milhão de eventos | 149 s | 1.000.000 eventos, 50.000 produtos e 250.000 reviews; silver = raw |
| 5 milhões | 223 s | 5.000.000 eventos, 250.000 produtos e 1.250.000 reviews; silver = raw |

Antes das correções da revisão, e com o heap padrão, foram medidos 48 s (20 mil),
59 s (200 mil) e 81 s (1 milhão); com 5 milhões e 4 GB, 227 s. O tempo do volume
de 1 milhão variou muito entre as duas medições (81 s e 149 s) sem que a causa
tenha sido isolada; o de 5 milhões ficou estável.

Com o heap padrão do Spark (1 GB), o job com 5 milhões termina com
`OutOfMemoryError`; por isso o `job_local.sh` usa 4 GB (variável `MEMORIA`). A
receita por categoria da gold é idêntica à do estágio `sql` nesse volume.

Gravando em uma pasta do Windows montada no container (`/mnt/c`), os mesmos 20 mil
eventos levaram cerca de 490 s: o tempo é gasto escrevendo e listando muitos
arquivos pequenos através da montagem.

### Compatibilidade com o Spark 3.3 (Glue 4.0)

O container usa Spark 3.5.1. Para conferir que o job não depende de algo mais
novo, os testes dele foram executados com PySpark 3.3.0 em um container
temporário (precisa de internet para baixar o pacote):

```bash
docker run --rm -v "$PWD":/app:ro mercadofacil bash -c \
  'pip install -q pyspark==3.3.0 && python -m pytest -q tests/test_job.py'
```

Os 11 testes passaram. **Limite:** o teste usa Java 17, e o Glue 4.0 usa Java 8 e
uma distribuição própria do Spark; o job rodou em `SUCCEEDED` no Glue 4.0, com 200 mil e com 5 milhões de eventos.

## 2. Custo e dimensionamento

### Job no Lab

**2 workers `G.1X`** (2 DPUs), o mínimo do Glue. O volume de 5 milhões de eventos
tem cerca de 624 MiB de JSON, muito abaixo da memória e do disco de um worker. O
`G.1X` (4 vCPUs, 16 GB) basta; um tipo maior só gastaria crédito. Sem repetição
automática e com limite de 30 minutos.

**Medido no Lab (06/12/2026):**

| Volume | Duração | DPU-segundos | Resultado |
|---|---|---|---|
| 200 mil eventos | 87 s | 174 | `SUCCEEDED`; silver = raw |
| 5 milhões de eventos | 193 s (3 m 13 s) | 386 (0,107 DPU-hora) | `SUCCEEDED`; silver = raw, quarentena vazia |

O Glue levou 193 s contra os 223 s do job local com 16 núcleos, e o custo da
execução foi de cerca de US$ 0,05 (0,107 DPU-hora × 0,44).

### Cenário: 1 TB em cada base

#### Preços unitários

Lista pública de preços da AWS para `us-east-1`, consultada em **05/12/2026**:
`https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/<serviço>/current/us-east-1/index.json`

| Item | Preço (US$) | Serviço na URL | Publicação da lista |
|---|---|---|---|
| S3 Standard, primeiros 50 TB | 0,023 por GB-mês | `AmazonS3` | 29/11/2026 |
| S3 PUT, COPY, POST, LIST | 0,005 por 1.000 | `AmazonS3` | 29/11/2026 |
| S3 GET e demais | 0,0004 por 1.000 | `AmazonS3` | 29/11/2026 |
| Glue ETL (versão 4.0) | 0,44 por DPU-hora | `AWSGlue` | 01/12/2026 |
| Glue Crawler | 0,44 por DPU-hora | `AWSGlue` | 01/12/2026 |
| Data Catalog | grátis até 1 milhão de objetos e de requisições | `AWSGlue` | 01/12/2026 |
| Athena | 5,00 por TB lido (mínimo de 10 MB por consulta, conforme a [página de preços](https://aws.amazon.com/athena/pricing/)) | `AmazonAthena` | 01/12/2026 |
| CloudWatch Logs, ingestão | 0,50 por GB | `AmazonCloudWatch` | 25/11/2026 |
| CloudWatch Logs, armazenamento | 0,03 por GB-mês | `AmazonCloudWatch` | 25/11/2026 |

#### Premissas

- 1 TB = 1.024 GB. Cada base ocupa 1 TB no formato que o job lê: eventos e
  reviews em JSON Lines, produtos e features em Parquet.
- 1 TB de eventos são cerca de 8,41 bilhões de linhas (130,8 bytes por linha).
- Reprocessamento completo **semanal** (4 execuções por mês).
- Retenção: `raw/` mantido; silver, gold e quarentena sobrescritos a cada execução.
- Razões de tamanho medidas com 5 milhões de eventos: silver de eventos 0,166 do
  JSON; silver de reviews 0,102; gold de eventos 0,186 sem partição e 0,159
  particionada. Silver de produtos: 1,0 (Parquet para Parquet). Quarentena: 1% de
  eventos e reviews.
- A razão das reviews é otimista, porque o gerador usa só 9 frases.
- A gold de 1 TB cobre 36 meses (233,6 milhões de eventos por mês); o dataset local
  tem 115 meses porque o gerador cria um evento por minuto. Por mês: 1.000
  consultas nas tabelas agregadas e 100 consultas de um mês na tabela de eventos
  particionada.
- 100 mil requisições de escrita e 500 mil de leitura no S3 por execução; 5 GB de
  log por execução, com 20 GB retidos.
- Entrada de dados e tráfego dentro da região sem cobrança.
- Crawler: 2 DPUs por 10 minutos a cada execução.

#### Tempo de processamento extrapolado

O job lê 3 TB (eventos, produtos e reviews; `features` só é armazenada). A base
é a **execução medida no Lab**: 806,8 MB lidos (eventos e reviews em JSON e
produtos em Parquet) em 386 DPU-segundos. Admitindo escala linear:

| Cenário | Conta | DPU-horas | Custo por execução |
|---|---|---|---|
| Base: a execução de 5 milhões escalada para 3 TB | 3 TB / 806,8 MB = 4.088; 386 × 4.088 / 3.600 = 438,3 | 438 | 438 × 0,44 = **192,72** |
| Otimista: só o ganho entre 200 mil e 5 milhões | 212 DPU-s para 774,8 MB; × 4.257 / 3.600 = 250,7 | 251 | 251 × 0,44 = **110,44** |

No 200 mil, o volume de entrada foi estimado em 32,0 MB, a partir dos tamanhos
dos arquivos em `raw/` (eventos 24,7 MiB, reviews 5,7 MiB e produtos 138 KiB).
O otimista desconta a partida do job, que pesa mais nas execuções pequenas (87 s
para 200 mil, contra 193 s para 5 milhões, com 25 vezes mais dados).

As DPU-horas são arredondadas para inteiro e o valor em dólar, para centavos.
A extrapolação, que antes usava o tempo local e dava US$ 445,72 por execução,
passou a usar a medição do Glue, que foi cerca de 2,3 vezes mais barata.

Com 100 DPUs (50 workers `G.2X`, mesmo preço por DPU e o dobro de memória e disco
por worker), a execução levaria de 2,5 a 4,4 horas. Para esse volume seria
preciso aumentar `spark.sql.shuffle.partitions` (o padrão, 200, deixaria
partições de vários GB). A extrapolação continua grosseira: vem de um volume
cerca de 4 mil vezes menor, com 2 workers, e não inclui o custo do *shuffle* em
rede nem o aumento de partições de saída.

#### Custo mensal de ponta a ponta

| Componente | Conta | US$/mês (base) |
|---|---|---|
| Glue ETL | 4 × 192,72 | 770,88 |
| S3 `raw/` | 4.096 GB × 0,023 | 94,21 |
| S3 silver | 1.298 GB × 0,023 | 29,85 |
| S3 gold | 353 GB × 0,023 | 8,12 |
| S3 quarentena e resultados do Athena | 21 GB × 0,023 | 0,48 |
| S3 requisições | 4 × (100 × 0,005 + 500 × 0,0004) | 2,80 |
| Crawler | 4 × 2 DPUs × 1/6 h × 0,44 | 0,59 |
| Data Catalog | 4 tabelas, dentro da faixa grátis | 0,00 |
| Athena, agregadas | 1.000 × 10 MB × 5,00/TB | 0,05 |
| Athena, um mês de eventos | 100 × 1,06 GB × 5,00/TB | 0,52 |
| CloudWatch Logs | 4 × 5 GB × 0,50 + 20 GB × 0,03 | 10,60 |
| **Total** | | **≈ 918** |

No cenário otimista o total fica em cerca de **US$ 589 por mês**.

**Como saíram os bytes lidos pelo Athena.** Medição de 5 milhões de eventos:
217.921 bytes para um mês particionado (44.640 eventos, 4,88 bytes por evento) e
28.770.326 bytes sem partição (5,75 bytes por evento do total). Escalando para
233,6 milhões de eventos por mês e 8,41 bilhões no total: 4,88 × 233,6 milhões =
1,06 GB por consulta particionada (100 × 1,06 GB × 5/TB = US$ 0,52); sem
partição, 5,75 × 8,41 bilhões = 45,1 GB por consulta (100 × 45,1 GB × 5/TB =
**US$ 22**). A escala linear ignora o rodapé fixo de cada arquivo Parquet.

#### O que domina e como reduzir

O **Glue** é cerca de 84% do total, seguido do armazenamento de `raw/`.

1. **Processar só o que chegou**, em vez de reprocessar tudo toda semana.
2. **Receber os eventos já em formato colunar**, evitando interpretar 1 TB de JSON.
3. **Gravar os eventos uma única vez na gold** (particionada). A cópia sem
   partição existe só para a comparação.
4. **Mover `raw/` antigo para classes mais baratas** com regra de ciclo de vida.
5. **Avaliar uma versão mais nova do Glue:** a mesma lista traz US$ 0,308 por
   DPU-hora para o Glue 6.0 (o projeto exige 4.0).

## 3. Organização física dos dados

A mesma tabela de eventos é gravada de duas formas:

| Tabela | Organização |
|---|---|
| `gold/eventos_sem_particao` | Parquet em 4 arquivos, sem partição |
| `gold/eventos_por_mes` | Parquet particionado por `ano_mes` |

Consultas comparadas: `scripts/consultas/03_um_mes_sem_particao.sql` e
`04_um_mes_particionado.sql`, idênticas exceto pela tabela.

### Estimativa local (não substitui o Athena)

Tamanho comprimido das colunas que a consulta usa, lido dos metadados do Parquet:

| Volume | Sem partição | Particionada (um mês) | Redução |
|---|---|---|---|
| 200 mil eventos | 1.051.703 bytes | 217.626 bytes | 79% |
| 1 milhão | 5.505.027 bytes | 217.868 bytes | 96% |
| 5 milhões (115 meses) | 28.767.037 bytes | 217.850 bytes | 99,2% |

**Por que difere:** na tabela particionada, o filtro em `ano_mes` escolhe a pasta
do mês e os demais arquivos nem são abertos. Na outra, o mês está espalhado pelos
4 arquivos, então é preciso ler a coluna `ano_mes` e as demais de todas as
linhas. O ganho cresce com o histórico. Consultas sobre todo o período não ganham
nada, e muitas partições pequenas aumentam o custo de listagem.

### O que mais muda os bytes lidos

A comparação não isola só a partição. Com 200 mil eventos:

| Coluna (bytes comprimidos) | Sem partição | Particionada |
|---|---|---|
| `event_id` | 1.333.051 | 1.212.524 |
| `product_id` | 510.389 | 546.548 |
| `ts` | 1.051.920 | 996.183 |
| `ano_mes`, gravada no arquivo | 76.121 | não existe (está no caminho) |
| `category`, `event_type`, `price` | 975.582 | 975.621 |

- **Ordem das linhas:** `repartition(4)` e `repartition("ano_mes")` agrupam as
  linhas de formas diferentes, o que muda a compressão.
- **Estatísticas por *row group*:** sem partição, os 4 *row groups* cobrem de
  `2024-01` a `2024-05`, então nenhum pode ser pulado pelo filtro.
- **Coluna extra:** `ano_mes` é cerca de 7% do que a consulta lê sem partição.
- **Número e tamanho dos arquivos:** muitos arquivos pequenos aumentam as
  requisições e o tempo, mesmo lendo menos bytes.

Os 975.621 bytes da coluna "Particionada" são `category`, `event_type` e `price`
de **todos** os arquivos (todos os meses); o mês lido pela consulta ocupa 217.626
bytes. Sem partição, a consulta lê 975.582 + 76.121 (`ano_mes`) = 1.051.703
bytes. As colunas `event_id`, `product_id` e `ts` estão na tabela, mas a consulta
não as lê. Nas colunas consultadas a diferença entre as organizações é mínima:
**a partição domina o ganho**.

### Medição no Athena

Medido no Lab em 06/12/2026, pelo `consultar.sh`, sobre a gold de 5 milhões de
eventos (as mesmas quatro consultas rodaram com 200 mil):

| Consulta | 200 mil: dados lidos | 5 milhões: dados lidos | 5 milhões: tempo |
|---|---|---|---|
| Receita por categoria | 151 B | 148 B | 592 ms |
| Funil por categoria | 769 B | 8.627 B | 653 ms |
| Um mês, sem partição | 1.051.626 B | 28.770.326 B | 1.019 ms |
| Um mês, particionada | 217.842 B | 217.921 B | 880 ms |

Com 5 milhões, a consulta de um mês leu **99,2% menos** dados na tabela
particionada (217.921 contra 28.770.326 bytes), igual à estimativa local pelos
metadados do Parquet. Com 200 mil a redução foi de 79,3%. A tabela particionada
lê quase o mesmo com os dois volumes, porque o mês consultado tem o mesmo número
de eventos (um por minuto); a sem partição cresce com o volume. O resultado
da receita por categoria foi idêntico ao do estágio `sql` local
(`casa`: 25.766.547,13). A saída bruta está em `evidencias/consultas_athena_*.txt`.

O tempo vem de uma única execução de cada consulta, sem repetição, e varia entre
execuções (a consulta de receita levou 592 ms pelo `consultar.sh` e 469 ms no
console, em execuções diferentes). **A conclusão se apoia nos bytes lidos, não no
tempo.**

## 4. IAM de menor privilégio

Descrição do que uma role equivalente à `LabRole` precisaria em produção. **Nada
disto é criado no Lab.** A relação de confiança permitiria só
`glue.amazonaws.com`.

### Job ETL

| Ações | Recurso |
|---|---|
| `s3:ListBucket`, restrito por `s3:prefix` | o bucket, prefixos `raw/`, `scripts/`, `silver/`, `quarentena/`, `gold/` |
| `s3:GetObject` | `raw/*`, `scripts/job.py` |
| `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` | `silver/*`, `quarentena/*`, `gold/*` |
| `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents` | grupos `/aws-glue/*` da conta |

O job relê a silver para conferir as contagens, e o modo de sobrescrita exige
apagar arquivos. Não há escrita nem exclusão em `raw/`. Dependendo do conector,
podem ser necessários objetos marcadores na raiz (`silver_$folder$`), a confirmar
nos logs.

### Crawler (role separada)

| Ações | Recurso |
|---|---|
| `s3:ListBucket`, `s3:GetObject` | `gold/*` |
| `glue:GetDatabase`, `glue:GetTable`, `glue:CreateTable`, `glue:UpdateTable`, `glue:BatchGetPartition`, `glue:BatchCreatePartition`, `glue:UpdatePartition` | o catálogo, o banco `mercadofacil` e suas tabelas |
| ações de `logs` acima | grupos `/aws-glue/*` |

Analistas teriam outra role: consultar no Athena, ler `gold/*` e o catálogo, e
escrever só na pasta de resultados.

## Ciclo de vida do dado na execução do Lab

O dataset de 5 milhões de eventos foi gerado localmente e enviado sem alteração para
`raw/` (938,7 MiB em 7 arquivos). O job Glue (2 workers `G.1X`) levou 193 s.

| Etapa | Local | O que acontece |
|---|---|---|
| raw | `raw/` | Arquivos originais, sem tipo e sem garantia de qualidade |
| silver | `silver/` | Tipos convertidos, duplicatas removidas, domínio e preço validados; Parquet |
| quarentena | `quarentena/` | Linhas rejeitadas com o motivo; ficou vazia (`raw = silver` nas três bases) |
| gold | `gold/` | Receita por categoria, funil por categoria e mês, eventos sem partição e particionados por mês |
| catálogo | Glue Data Catalog | O crawler registrou 4 tabelas |
| informação | Athena | SQL sobre a gold; a receita por categoria é igual ao cálculo local |

No Athena, um mês leu 28.770.326 bytes na tabela sem partição e 217.921 na
particionada (redução de cerca de 99,2%).
