# Modelo dimensional

DDL e consulta analítica em [`modelo-dimensional.sql`](modelo-dimensional.sql).
O teste `tests/test_modelo_dimensional.py` cria as tabelas, carrega a amostra e
executa a consulta (em SQLite).

## Grão

**Uma linha da `fato_evento` é um evento de um usuário sobre um produto**
(`event_id`). É o grão mais fino disponível: permite calcular funil, receita e
comportamento sem perder informação. Agregar antes (por dia ou categoria)
impediria perguntas novas.

## Esquema estrela

| Tabela | Chave | Conteúdo | Justificativa |
|---|---|---|---|
| `fato_evento` | `event_id` | Chaves das dimensões, `ts` e medidas | Fato transacional |
| `dim_produto` | `product_id` | Título, categoria, marca, preço de catálogo | Categoria e marca são os cortes de negócio |
| `dim_usuario` | `user_id` | `user_bucket` | Ponto de extensão para atributos futuros, sem dados pessoais diretos |
| `dim_data` | `data_key` (AAAAMMDD) | Data, ano, mês, dia | Agrupar por período sem calcular a partir do `ts` |
| `dim_tipo_evento` | `tipo_key` | `event_type`, etapa do funil | Ordena o funil e fecha o domínio dos tipos |

## Chaves

| Chave | Tipo | Justificativa |
|---|---|---|
| `event_id` (PK da fato) | Natural, dimensão degenerada | Já é única na origem, garante uma linha por evento e permite achar duplicatas; não há atributos que justifiquem uma dimensão |
| `product_id` | Natural, inteiro | Estável e já presente nos eventos; evita uma etapa de troca de chaves na carga |
| `user_id` | Natural pseudônima, inteiro | Permite agrupar por usuário sem trazer dados pessoais diretos. Não leva *hash* (recomendado em `fundamentos.md` para produção) porque o enunciado exige `revenue_by_user` em ordem numérica de `user_id`, o que um *hash* quebraria; as tabelas de negócio da nuvem não têm `user_id` |
| `data_key` | Inteiro `AAAAMMDD` | Calculável a partir do `ts` sem consulta à dimensão, legível e ordenável |
| `tipo_key` | Substituta, inteiro | Domínio pequeno e fechado; a fato guarda um número em vez do texto repetido |

As chaves da fato referenciam as dimensões (`REFERENCES`), para que um evento
sem produto, data, usuário ou tipo conhecido seja rejeitado na carga. O custo de
usar chaves naturais é não guardar versões de um mesmo produto (veja Limitações).

## Medidas

| Medida | Definição | Aditividade |
|---|---|---|
| `quantidade` | Sempre 1 | Aditiva em todas as dimensões |
| `valor_evento` | Preço visto no evento | Somável, mas só tem sentido filtrando o tipo do evento |
| `receita` | `valor_evento` se `purchase`, senão 0 | Aditiva em todas as dimensões |

O preço do evento difere do `preco_catalogo`, por isso a receita fica na fato.

## Consulta analítica

**Pergunta:** em cada mês, quais categorias convertem menos visualizações em
compras, e quanto faturam?

Resultado sobre a amostra:

| ano | mês | categoria | visualizações | compras | compras por 100 views | receita |
|---|---|---|---|---|---|---|
| 2024 | 1 | eletronicos | 16 | 2 | 12,50 | 679,58 |
| 2024 | 1 | livros | 16 | 2 | 12,50 | 885,52 |
| 2024 | 1 | moda | 8 | 2 | 25,00 | 251,16 |

A razão é entre contagens de eventos, não uma conversão por sessão: os dados não
têm identificador de sessão.

## Limitações

- As dimensões não guardam histórico: se um produto mudar de categoria, as vendas
  antigas passam a ser contadas na nova (seria preciso dimensão do tipo 2).
- As reviews não têm usuário nem data, então ficariam em outra fato, ligada só a
  `dim_produto`.
