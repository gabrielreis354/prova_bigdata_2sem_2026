# Visualização

> **Nota:** os gráficos usam a **amostra** (60 eventos e 3 das 5 categorias), por
> decisão de projeto: assim podem ser regenerados em qualquer máquina, sem os
> 5 milhões de eventos. Por isso a liderança de `livros` aqui é efeito do tamanho
> pequeno e **não deve ser lida como conclusão de negócio**. Os resultados em
> escala, com as 5 categorias (liderança de `casa`, 20,20%), estão em
> [`analise.md`](analise.md). Os valores estão em reais apenas por convenção do
> projeto; o enunciado não define a moeda.

Gráficos gerados no host a partir das saídas dos estágios sobre a amostra:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-docs.txt
python scripts/graficos.py saida docs/img
```

O diretório `saida/` precisa conter `dashboard_dataset.csv` e
`pipeline_summary.json` (comandos em [`api.md`](api.md#como-subir)).

## 1. Quais categorias concentram a receita?

![Receita por categoria](img/receita_por_categoria.png)

**Leitura:** `livros` lidera com R$ 885,52 (48,76%), e junto com `eletronicos`
responde por 86% da receita do ranking.

**Tipo de gráfico:** barras horizontais ordenadas, porque a pergunta compara
valores entre categorias; o comprimento é fácil de comparar e os nomes ficam
legíveis. Uma pizza dificultaria comparar fatias próximas.

## 2. Em que etapa o funil perde mais?

![Funil de eventos](img/funil_de_eventos.png)

**Leitura:** a maior perda é entre visualizar e adicionar ao carrinho: de 40
visualizações para 14 adições (35%), e 6 compras (15% das visualizações).

**Tipo de gráfico:** barras na ordem das etapas, porque a pergunta é sobre a
queda entre etapas sequenciais; todas partem da mesma base zero.

## Limitações

- A amostra tem 60 eventos e 3 das 5 categorias: não sustenta decisão de negócio.
- São contagens de eventos, não de usuários nem de sessões; não é um funil por
  jornada individual.
- A participação é calculada sobre o ranking (até 5 categorias).
