# Análise dos resultados

## 1. Resultados na amostra

Saída do `pipeline` sobre `data/amostra/`:

| Indicador | Valor |
|---|---|
| Eventos por tipo | 40 `view`, 14 `add_to_cart`, 6 `purchase` |
| Produtos por categoria | 4 `eletronicos`, 3 `livros`, 3 `moda` |
| Usuários com receita | 6 |
| Ranking de categorias | `livros` (885,52), `eletronicos` (679,58), `moda` (251,16) |
| Acurácia do modelo | 0,9444 |
| Sentimento | 10 `neg`, 3 `neu`, 2 `pos` |

## 2. Resultados em escala (execução local)

Dataset padrão, com 5 milhões de eventos, 250 mil produtos e 1,25 milhão de
reviews:

| Indicador | Valor |
|---|---|
| Eventos por tipo | 3.002.011 `view`, 1.497.651 `add_to_cart`, 500.338 `purchase` |
| Produtos por categoria | 50.240 `casa`, 50.217 `eletronicos`, 49.497 `esporte`, 49.879 `livros`, 50.167 `moda` |
| Usuários com receita | 50 |
| Ranking de categorias | `casa` (25.766.547,13; 20,20%), `eletronicos` (25.745.953,17; 20,18%), `moda` (25.674.345,26; 20,12%), `livros` (25.315.759,77; 19,84%), `esporte` (25.076.682,32; 19,66%) |
| Acurácia do modelo | 0,8112 |
| Sentimento | 416.584 `neg`, 416.760 `neu`, 416.656 `pos` |

A receita por categoria do estágio `sql` é idêntica à da gold calculada pelo job
sobre o mesmo volume. Os estágios `sql`, `dw`, `viz`, `ml` e `nlp` rodaram com a
memória padrão do Spark; o job precisou de 4 GB (veja
[`../aws-lab/nuvem.md`](../aws-lab/nuvem.md)).

As categorias ficam quase empatadas porque o gerador sorteia tudo de forma
uniforme. A liderança de `livros` na amostra é efeito do tamanho pequeno.

**Glue e Athena (Learner Lab, 06/12/2026):** o job com 5 milhões de eventos terminou em `SUCCEEDED` (193 s, 2 workers `G.1X`), com `silver = raw` e quarentena vazia; a receita por categoria no Athena é igual à do estágio `sql` (`casa`: 25.766.547,13). Detalhes em `aws-lab/nuvem.md`.

## 3. Qualidade do modelo

### Por que `event_type_idx` não pode ser feature

O rótulo `converteu` vale 1 exatamente quando o evento é `purchase`, e
`event_type_idx` é o código do tipo do evento. Usá-lo é **vazamento de dados**: o
modelo leria a resposta e teria acurácia perfeita, sem prever nada. No momento da
previsão, o tipo do evento é justamente o que se quer descobrir.

### Linha de base

**"Nunca compra"** (prever sempre 0). É a escolha adequada porque as compras são
cerca de 10% dos eventos: um modelo precisa superar isso para ter utilidade.

| Conjunto | Acurácia do modelo | Linha de base | Precisão | Recall | F1 | AUC |
|---|---|---|---|---|---|---|
| Amostra (teste com 18 eventos, 2 compras) | 0,9444 | 0,8889 | 1,0000 | 0,5000 | 0,6667 | 0,7500 |
| 200 mil eventos | 0,8127 | 0,9008 | 0,0964 | 0,1062 | 0,1011 | 0,4983 |
| 5 milhões (teste com 1,5 milhão, 149.927 compras) | 0,8112 | 0,9000 | 0,0989 | 0,1097 | 0,1040 | 0,4994 |

- Na amostra, a vantagem sobre a linha de base é de **um único exemplo**. Não é
  evidência de capacidade preditiva.
- Com 200 mil e com 5 milhões o modelo é **pior que a linha de base**, e a AUC
  de 0,50 equivale ao acaso. Mais dados não ajudaram.
- A acurácia no treino é praticamente 1,0 (0,9995 em 5 milhões) e a árvore chega
  à profundidade 93 com 200 mil e 143 com 5 milhões: ela decora o treino
  (*overfitting*).
- A causa está nos dados: o gerador sorteia o tipo do evento sem depender de
  preço, usuário ou produto. Não há sinal para aprender.

## 4. Sentimento comparado com o `rating`

Amostra (15 reviews; não há nota 5):

| rating | neg | neu | pos |
|---|---|---|---|
| 1 | 5 | 0 | 0 |
| 2 | 5 | 0 | 0 |
| 3 | 0 | 3 | 0 |
| 4 | 0 | 0 | 2 |

Com 1,25 milhão de reviews a concordância também é total:

| rating | neg | neu | pos |
|---|---|---|---|
| 1 | 207.701 | 0 | 0 |
| 2 | 208.883 | 0 | 0 |
| 3 | 0 | 416.760 | 0 |
| 4 | 0 | 0 | 208.363 |
| 5 | 0 | 0 | 208.293 |

**Isso não valida o método.** O gerador define o `rating` a partir da mesma frase
que gera o texto, e há só 9 frases, compatíveis com o léxico.

## 5. Limitações do sentimento por léxico

- **Negação:** `nao` conta como palavra negativa e `recomendo` como positiva. Em
  "nao recomendo" sozinho haveria empate (`neu`), embora a opinião seja negativa.
  "nao ruim" seria `neg`.
- **Ironia e contexto** não são percebidos.
- **Vocabulário fechado:** `rapido` não está no léxico, só `rapida`.
- **Sem normalização:** o contrato separa por espaço; maiúsculas, acentos e
  pontuação ("ótimo!") deixam de casar.
- **Sem peso:** "pessimo" e "fraco" valem o mesmo.

## 6. O que melhoraríamos

1. Tratar negação e normalizar texto (minúsculas, acentos, pontuação).
2. Treinar um classificador de sentimento usando o `rating` como rótulo, com
   dados reais, e avaliar em frases não vistas.
3. Para a conversão: features de comportamento anterior ao evento (visualizações
   e carrinhos do usuário sobre o produto), divisão temporal entre treino e teste,
   limite de profundidade da árvore e métricas para classe rara (F1, AUC).
4. Dados com sessão e com mais usuários, para medir um funil por jornada.
