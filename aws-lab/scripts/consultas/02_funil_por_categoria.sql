SELECT category,
       SUM(visualizacoes) AS visualizacoes,
       SUM(carrinhos)     AS carrinhos,
       SUM(compras)       AS compras,
       SUM(receita)       AS receita
FROM funil_categoria_mes
GROUP BY category
ORDER BY category
