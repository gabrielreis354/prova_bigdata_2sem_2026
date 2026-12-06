# API de consulta (local)

Serviço HTTP somente de leitura sobre os resultados do pipeline. Lê os arquivos
uma vez, na partida; para ver dados novos é preciso reiniciar.

## Como subir

A API lê quatro arquivos de um mesmo diretório. Gere-os apontando o `--output`
para o mesmo lugar (aqui, `saida/`):

```bash
docker build -t mercadofacil .
mf() { docker run --rm --network none -v "$PWD/saida":/saida mercadofacil ./run.sh "$@"; }

mf sql      --input data/amostra                    --output /saida/revenue_by_category.csv
mf dw       --input /saida/revenue_by_category.csv  --output /saida/top_categories.csv
mf viz      --input /saida/top_categories.csv       --output /saida/dashboard_dataset.csv
mf pipeline --input data/amostra                    --output /saida/pipeline_summary.json

docker run --rm -p 8000:8000 -v "$PWD/saida":/saida mercadofacil ./run.sh api --input /saida
```

Porta padrão `8000`; use `--port` para mudar. Encerre com `Ctrl+C` ou
`docker stop`. Use o usuário padrão da imagem: com `--user` e um UID que não
existe nela, o Spark não inicia.

## Endpoints

Respostas em JSON UTF-8, com chaves ordenadas.

| Método e caminho | Resposta |
|---|---|
| `GET /health` | `{"status": "ok"}` |
| `GET /receita-por-categoria` | Lista de `{"category", "revenue"}`, ordenada por `category` |
| `GET /receita-por-categoria/{categoria}` | Um objeto `{"category", "revenue"}` |
| `GET /top-categorias` | Lista de `{"category", "pct_share", "rank", "revenue"}`, ordenada por `rank` |
| `GET /resumo` | Conteúdo de `pipeline_summary.json` |

`revenue` e `pct_share` são texto com 2 casas; `rank` é inteiro.

## Erros

| Situação | Status | Corpo |
|---|---|---|
| Caminho inexistente | 404 | `{"erro": "caminho inexistente: /x"}` |
| Categoria inexistente | 404 | `{"erro": "categoria inexistente: casa"}` |
| Método diferente de `GET` em caminho conhecido | 405 (com `Allow: GET`) | `{"erro": "método não permitido: POST"}` |
| `Content-Length` que não é um inteiro não negativo | 400 | `{"erro": "Content-Length inválido"}` |
| `HEAD` em caminho conhecido (é um método diferente de `GET`) | 405 (com `Allow: GET`) | cabeçalhos e `Content-Length` do JSON, sem corpo |
| Caminho com barra final, como `/health/` | 404 | `{"erro": "caminho inexistente: /health/"}` (o caminho correto é `/health`) |
| Requisição que o servidor HTTP não aceita (URL longa demais, versão não suportada) | 400, 414 ou 505 | `{"erro": "<mensagem>"}` |

Se faltar um dos quatro arquivos ou o cabeçalho estiver errado, o comando termina
com código diferente de 0 e informa o arquivo.

## Exemplos

```bash
$ curl -s http://127.0.0.1:8000/health
{"status": "ok"}

$ curl -s http://127.0.0.1:8000/receita-por-categoria
[{"category": "eletronicos", "revenue": "679.58"}, {"category": "livros", "revenue": "885.52"}, {"category": "moda", "revenue": "251.16"}]

$ curl -s http://127.0.0.1:8000/receita-por-categoria/livros
{"category": "livros", "revenue": "885.52"}

$ curl -s http://127.0.0.1:8000/top-categorias
[{"category": "livros", "pct_share": "48.76", "rank": 1, "revenue": "885.52"}, {"category": "eletronicos", "pct_share": "37.42", "rank": 2, "revenue": "679.58"}, {"category": "moda", "pct_share": "13.83", "rank": 3, "revenue": "251.16"}]

$ curl -s http://127.0.0.1:8000/resumo
{"categorias_ranqueadas": ["livros", "eletronicos", "moda"], "event_counts": {"add_to_cart": 14, "purchase": 6, "view": 40}, "ml_accuracy": 0.9444, "products_por_categoria": {"eletronicos": 4, "livros": 3, "moda": 3}, "sentiment_counts": {"neg": 10, "neu": 3, "pos": 2}, "top_category": "livros", "usuarios_com_receita": 6}

$ curl -s -i -X POST http://127.0.0.1:8000/resumo
HTTP/1.0 405 Method Not Allowed
Allow: GET

{"erro": "método não permitido: POST"}
```

## Testes

`tests/test_pipeline_api.py` sobe o serviço em processo próprio e verifica os
endpoints, os erros 404 e 405, o encerramento com código 0 e 100 requisições em
20 *threads* enquanto outro cliente mantém uma requisição incompleta aberta.
