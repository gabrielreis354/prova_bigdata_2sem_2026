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
   não fechar. O total do raw é contado na leitura, **antes** da classificação,
   para que um erro em um *join* (linha repetida ou perdida) apareça.

## O que é tolerado na conversão

Como a leitura é textual, o tipo escrito no JSON não importa, só o conteúdo.

| Entrada | Resultado |
|---|---|
| número entre aspas (`"price": "10.5"`, `"user_id": "5"`) | aceito |
| inteiro com zeros à esquerda (`"007"`) | aceito, convertido para 7 |
| `price` com espaços nas pontas ou em notação científica (`" 10.5 "`, `"1e3"`) | aceito |
| inteiro com espaços (`" 5 "`), com casa decimal (`5.0`) ou booleano | `tipo_invalido` |
| `price` com vírgula decimal (`"10,5"`) | `tipo_invalido` |
| `event_id` ou `review_id` numérico | aceito como texto |

A tolerância a números entre aspas é intencional e coerente com o *parser* do
estágio `nosql`. Espaços são aceitos no preço, mas não em campos inteiros, que são
chaves e precisam estar bem formados.

## Eventos (`events.jsonl`)

| Ordem | Motivo | Rejeita quando |
|---|---|---|
| 1 | `linha_ilegivel` | a linha não é um objeto JSON válido |
| 2 | `campo_nulo` | falta ou é nulo algum de `event_id`, `user_id`, `product_id`, `event_type`, `price`, `ts` |
| 3 | `id_vazio` | `event_id` vazio ou só com espaços |
| 4 | `tipo_invalido` | `user_id`, `product_id` ou `ts` não é inteiro, ou `price` não é número |
| 5 | `event_type_invalido` | `event_type` fora de `view`, `add_to_cart`, `purchase` |
| 6 | `preco_invalido` | `price` é `NaN`, infinito, menor ou igual a zero (inclusive depois de arredondar para 2 casas) ou não cabe em `decimal(18,2)` |
| 7 | `duplicado` | `event_id` repetido: fica a ocorrência de menor `ts` (empate: ordem do texto da linha) |
| 8 | `produto_inexistente` | `product_id` não está na silver de produtos |

Tipos na silver: `event_id` e `event_type` texto; `user_id`, `product_id` e `ts`
inteiros longos; `price` `decimal(18,2)`.

## Produtos (`products.parquet`)

| Ordem | Motivo | Rejeita quando |
|---|---|---|
| 1 | `campo_nulo` | falta algum de `product_id`, `category`, `brand`, `price`, `title` |
| 2 | `tipo_invalido` | `product_id` não é inteiro ou `price` não é número |
| 3 | `preco_invalido` | mesma regra dos eventos |
| 4 | `duplicado` | mesmo `product_id` depois de convertido para inteiro (`"7"` e `"007"` são o mesmo): fica a primeira na ordem do texto do registro |

Tipos na silver: `product_id` inteiro longo; `price` `decimal(18,2)`; demais texto.

## Reviews (`reviews.jsonl`)

| Ordem | Motivo | Rejeita quando |
|---|---|---|
| 1 | `linha_ilegivel` | a linha não é um objeto JSON válido |
| 2 | `campo_nulo` | falta algum de `review_id`, `product_id`, `rating`, `text` |
| 3 | `id_vazio` | `review_id` vazio ou só com espaços |
| 4 | `tipo_invalido` | `product_id` ou `rating` não é inteiro |
| 5 | `rating_invalido` | `rating` fora de 1 a 5 |
| 6 | `texto_vazio` | `text` vazio ou só com espaços |
| 7 | `duplicado` | `review_id` repetido: fica a primeira na ordem do texto da linha |
| 8 | `produto_inexistente` | `product_id` não está na silver de produtos |

Tipos na silver: `product_id` inteiro longo; `rating` inteiro; demais texto.

## Consequências

- Um produto rejeitado leva os seus eventos e reviews para
  `produto_inexistente`. A receita da gold pode então ficar menor que a do
  estágio `sql`, que não valida preços. Nos dados do gerador as duas são iguais.
- `features.parquet` e `products.json` ficam só em `raw/`: nenhuma tabela da gold
  os usa.
