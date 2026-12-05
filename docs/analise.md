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

## 2. Resultados em volume maior (execução local)

Com 200 mil eventos, os 10 estágios com saída executaram no container:

| Indicador | Valor |
|---|---|
| Eventos por tipo | 120.245 `view`, 59.848 `add_to_cart`, 19.907 `purchase` |
| Ranking | `eletronicos` 20,71%, `livros` 20,02%, `esporte` 19,91%, `casa` 19,69%, `moda` 19,67% |
| Usuários com receita | 50 |
| Acurácia do modelo | 0,8127 |
| Sentimento (50 mil reviews) | 16.396 `neg`, 16.853 `neu`, 16.751 `pos` |

Com 5 milhões de eventos, localmente: 3.002.011 `view`, 1.497.651 `add_to_cart`
e 500.338 `purchase`, com receita para os 50 usuários.

As categorias ficam quase empatadas em volume maior porque o gerador sorteia tudo
de forma uniforme. A liderança de `livros` na amostra é efeito do tamanho pequeno.

**Não medidos com 5 milhões:** receita por categoria, modelo e sentimento; os
valores desses itens são os de 200 mil.

**Pendente:** resultados do Glue Job sobre o dataset em escala no Learner Lab.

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
| Amostra (teste com 18 eventos, 2 compras) | 0,9444 | 0,8889 | | | | |
| 200 mil eventos | 0,8127 | 0,9008 | 0,0964 | 0,1062 | 0,1011 | 0,4983 |

- Na amostra, a vantagem sobre a linha de base é de **um único exemplo**. Não é
  evidência de capacidade preditiva.
- Com 200 mil eventos o modelo é **pior que a linha de base**, e a AUC de 0,50
  equivale ao acaso.
- A acurácia no treino é praticamente 1,0 e a árvore chega à profundidade 93: ela decora o
  treino (*overfitting*).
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

Com 50 mil reviews a concordância também é total: notas 1 e 2 viram `neg`
(16.396), nota 3 vira `neu` (16.853) e notas 4 e 5 viram `pos` (16.751).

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
