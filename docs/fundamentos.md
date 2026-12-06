# Fundamentos de Big Data na MercadoFacil

Os números vêm da amostra (`data/amostra/`, seed 42) e do dataset em escala do
mesmo gerador. Os dados são sintéticos.

## 1. O que define o problema como Big Data

Escolhemos três características que os dados sustentam, e o valor que justifica
o esforço.

### Volume

| Medida | Amostra | Escala (padrão) |
|---|---|---|
| Eventos | 60 | 5.000.000 |
| Tamanho do `events.jsonl` | 7.730 bytes | 653.947.457 bytes (623,6 MiB), medido |
| Produtos | 10 | 250.000 |
| Reviews | 15 | 1.250.000 |

Gerar só o `events.jsonl` e o `titles.txt` em escala consumiu 199 s e um pico de
3,3 GB de memória em um processo Python. Gerar todos os formatos passou de
5,6 GB e o processo foi encerrado na última etapa. O volume padrão ainda cabe em uma
máquina, mas já pressiona um notebook com 7,6 GB. No cenário de custo do projeto,
1 TB de eventos (1.024 GB, a unidade cobrada pela AWS) corresponde a cerca de
8,4 bilhões de linhas (130,8 bytes por
linha), o que não cabe em uma máquina comum.

**Métrica escolhida:** linhas e bytes por base, porque determinam o tempo de
leitura, a memória e o custo de consulta.

### Variedade

São quatro formatos para o mesmo domínio: JSON Lines (eventos e reviews), array
JSON (produtos), Parquet (eventos, produtos e features) e texto puro (títulos).
Há dados estruturados (preço, tipo do evento) e texto livre (reviews).

Com 200 mil eventos, o `events.jsonl` ocupa 25.881.119 bytes e o
`events.parquet`, 3.468.791 bytes: cerca de 7,5 vezes menos.

**Métrica escolhida:** número de formatos e razão de tamanho entre eles, porque
decidem o formato das camadas tratadas.

### Veracidade

- O gerador não produz duplicatas, nulos ou preços inválidos. Em produção isso
  não pode ser presumido, por isso a silver valida e envia rejeitados à quarentena.
- O preço do evento varia entre 90% e 110% do preço de catálogo. A receita deve
  usar o preço do evento.
- As reviews saem de apenas 9 frases distintas (7 aparecem na amostra).
- Há somente 50 usuários distintos na escala (39 na amostra), o que não é
  realista para 5 milhões de eventos.

**Métrica escolhida:** cardinalidade dos campos e taxa de registros inválidos,
porque limitam o que se pode concluir. Em 200 mil eventos gerados, a taxa é 0%:
nenhum `event_id` duplicado, campo nulo, tipo fora do domínio ou preço não
positivo. No job local com os 5 milhões, a quarentena também ficou vazia.

### Valor

Nos 5 milhões de eventos há 3.002.011 visualizações (60,0%), 1.497.651 adições
ao carrinho (30,0%) e 500.338 compras (10,0%). Entender onde o funil perde e
quais categorias faturam é o que justifica a plataforma.

### Por que não destacamos a velocidade

O gerador cria um evento a cada 60 segundos, ou 1.440 por dia. Isso não é um
problema de velocidade. O estágio `stream` demonstra o consumo em fluxo, mas os
dados não justificam, hoje, uma arquitetura de tempo real.

## 2. Estratégia de escalabilidade

**Escala horizontal, com armazenamento separado do processamento:** arquivos no
S3 e Spark gerenciado (Glue), em que o número de workers é ajustado ao volume.

| Decisão | Justificativa | Trade-off |
|---|---|---|
| Spark distribuído | O mesmo código roda de 60 linhas a bilhões, dividindo o trabalho em partições | Há custo fixo de partida: na amostra, cada estágio com Spark leva de 9 a 14 s |
| S3 separado do processamento | Os dados persistem sem cluster ligado | Leitura pela rede, sem a localidade de dados do HDFS |
| Parquet nas camadas tratadas | Menor e colunar: a consulta lê só as colunas usadas | Não é legível como texto e exige esquema |
| Partição por mês | Consultas de um período leem menos arquivos | Não ajuda consultas que varrem todo o histórico |

A alternativa, escala vertical (uma máquina maior), é mais simples e evita o
*shuffle* pela rede, mas tem teto, custo crescente e um único ponto de falha.

Medições locais em escala (5 milhões de eventos, uma máquina): `wordcount` sobre
250 mil títulos em 12 s, `stream` entre 28 e 77 s (conforme a carga da máquina) e `rdd` em cerca de 30 s. Para esse volume, uma
máquina basta; a escala horizontal passa a ser necessária na ordem de grandeza
do cenário de 1 TB.

## 3. Riscos éticos e de privacidade

A norma de referência é a **LGPD (Lei 13.709/2018)**.

| Dado | Cuidado | Base na LGPD |
|---|---|---|
| `user_id` | Identificador pseudônimo: ligado a um cadastro, identifica a pessoa. Não é anonimização | Art. 5º, I (dado pessoal); art. 13, § 4º (pseudonimização); art. 12 (anonimização) |
| Histórico de eventos (`product_id`, `price`, `ts`) | Revela hábitos e poder de compra e permite formar perfil | Art. 6º, I (finalidade) e III (necessidade); art. 20 (decisões automatizadas) |
| `text` das reviews | Texto livre pode conter nome, telefone ou endereço, ou dados sensíveis | Art. 6º, III; art. 11 (dados sensíveis) |

Medidas que adotaríamos:

1. **Minimização:** tabelas de negócio agregadas, sem `user_id` quando a
   pergunta não exige.
2. **Pseudonimização com chave separada:** trocar o `user_id` por um *hash* com
   segredo guardado fora do data lake.
3. **Acesso por menor privilégio:** `raw/` restrito ao processamento; analistas
   leem só a gold.
4. **Criptografia** em repouso e em trânsito e bucket privado (art. 46).
5. **Retenção definida** e processo para atender pedidos de exclusão (art. 18).
6. **Filtro de dados pessoais** no texto das reviews antes de expor.
7. **Cuidado com vieses:** não usar o modelo de conversão para tratar usuários
   de forma diferente sem revisão.

## HDFS: blocos e espaço do `events.jsonl` em escala

Tamanho medido: **653.947.457 bytes**. Bloco de 128 MB (134.217.728 bytes,
unidade usada pelo HDFS) e fator de replicação 3.

```text
blocos          = teto(653.947.457 / 134.217.728) = teto(4,87) = 5
                  4 blocos cheios + 1 bloco de 117.076.545 bytes (111,7 MiB)
réplicas        = 5 blocos × 3 = 15 réplicas de bloco
espaço bruto    = 653.947.457 × 3 = 1.961.842.371 bytes (1,83 GiB)
```

O último bloco ocupa só o tamanho real do dado, não os 128 MB.

- **Tamanho do bloco:** é a unidade de distribuição. Cinco blocos permitem até
  cinco tarefas de leitura em paralelo. Blocos grandes mantêm pequena a tabela de
  metadados do NameNode e reduzem o tempo gasto posicionando o disco.
- **Replicação 3:** cada bloco existe em três DataNodes. O dado sobrevive à perda
  de duas cópias, o sistema recria réplicas quando um nó cai e há mais opções para
  processar o bloco onde ele está. O preço é o triplo de armazenamento.
