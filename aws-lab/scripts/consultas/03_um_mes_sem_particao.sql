SELECT category,
       COUNT(*) AS eventos,
       SUM(CASE WHEN event_type = 'purchase' THEN price END) AS receita
FROM eventos_sem_particao
WHERE ano_mes = '2024-03'
GROUP BY category
ORDER BY category
