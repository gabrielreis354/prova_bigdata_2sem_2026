# Regras da camada silver

Implementadas em [`job/job.py`](job/job.py) e testadas em
`tests/test_job.py` com registros inválidos criados pelo próprio teste, porque o
gerador não produz nenhum.

## Como a classificação funciona

1. Os campos são lidos como **texto**. Assim um valor inválido é detectado, em
   vez de virar nulo na conversão.
2. Cada linha recebe **um motivo**: o da primeira regra violada, na ordem das
   tabelas abaixo.
3. A duplicidade é avaliada só entre linhas aprovadas nas regras anteriores, para
   que uma linha inválida não elimine uma válida com a mesma chave.
4. A existência do produto é conferida por último.
5. Linhas aprovadas são convertidas e gravadas em Parquet em `silver/<base>/`.
   Rejeitadas vão para `quarentena/<base>/`, em JSON, com `original` e `motivo`.
6. Para cada base, o job confere `silver + quarentena = raw` e falha se a conta
   não fechar.

## Eventos (`events.jsonl`)

| Ordem | Motivo | Rejeita quando |
|---|---|---|
| 1 | `linha_ilegivel` | a linha não é um objeto JSON válido |
| 2 | `campo_nulo` | falta ou é nulo algum de `event_id`, `user_id`, `product_id`, `event_type`, `price`, `ts` |
| 3 | `tipo_invalido` | `user_id`, `product_id` ou `ts` não é inteiro, ou `price` não é número |
| 4 | `event_type_invalido` | `event_type` fora de `view`, `add_to_cart`, `purchase` |
| 5 | `preco_invalido` | `price` é `NaN`, infinito, menor ou igual a zero (inclusive depois de arredondar para 2 casas) ou não cabe em `decimal(18,2)` |
| 6 | `duplicado` | `event_id` repetido: fica a ocorrência de menor `ts` (empate: ordem do texto da linha) |
| 7 | `produto_inexistente` | `product_id` não está na silver de produtos |

Tipos na silver: `event_id` e `event_type` texto; `user_id`, `product_id` e `ts`
inteiros longos; `price` `decimal(18,2)`.

## Produtos (`products.parquet`)

| Ordem | Motivo | Rejeita quando |
|---|---|---|
| 1 | `campo_nulo` | falta algum de `product_id`, `category`, `brand`, `price`, `title` |
| 2 | `tipo_invalido` | `product_id` não é inteiro ou `price` não é número |
| 3 | `preco_invalido` | mesma regra dos eventos |
| 4 | `duplicado` | `product_id` repetido: fica a primeira na ordem do texto do registro |

Tipos na silver: `product_id` inteiro longo; `price` `decimal(18,2)`; demais texto.

## Reviews (`reviews.jsonl`)

| Ordem | Motivo | Rejeita quando |
|---|---|---|
| 1 | `linha_ilegivel` | a linha não é um objeto JSON válido |
| 2 | `campo_nulo` | falta algum de `review_id`, `product_id`, `rating`, `text` |
| 3 | `tipo_invalido` | `product_id` ou `rating` não é inteiro |
| 4 | `rating_invalido` | `rating` fora de 1 a 5 |
| 5 | `texto_vazio` | `text` vazio ou só com espaços |
| 6 | `duplicado` | `review_id` repetido: fica a primeira na ordem do texto da linha |
| 7 | `produto_inexistente` | `product_id` não está na silver de produtos |

Tipos na silver: `product_id` inteiro longo; `rating` inteiro; demais texto.

## Consequências

- Um produto rejeitado leva os seus eventos e reviews para
  `produto_inexistente`. A receita da gold pode então ficar menor que a do
  estágio `sql`, que não valida preços. Nos dados do gerador as duas são iguais.
- `features.parquet` e `products.json` ficam só em `raw/`: nenhuma tabela da gold
  os usa.
