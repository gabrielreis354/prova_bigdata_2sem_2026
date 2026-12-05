-- Modelo dimensional da MercadoFacil (esquema estrela).
-- Grão da fato: um evento de um usuário sobre um produto.

CREATE TABLE dim_produto (
    product_id      INTEGER PRIMARY KEY,
    title           VARCHAR(200) NOT NULL,
    category        VARCHAR(50)  NOT NULL,
    brand           VARCHAR(50)  NOT NULL,
    preco_catalogo  DECIMAL(10, 2) NOT NULL
);

CREATE TABLE dim_usuario (
    user_id         INTEGER PRIMARY KEY,   -- identificador pseudônimo
    user_bucket     INTEGER NOT NULL
);

CREATE TABLE dim_data (
    data_key        INTEGER PRIMARY KEY,   -- AAAAMMDD
    data            DATE    NOT NULL,
    ano             INTEGER NOT NULL,
    mes             INTEGER NOT NULL,
    dia             INTEGER NOT NULL
);

CREATE TABLE dim_tipo_evento (
    tipo_key        INTEGER PRIMARY KEY,
    event_type      VARCHAR(20) NOT NULL UNIQUE,
    etapa_funil     INTEGER     NOT NULL
);

CREATE TABLE fato_evento (
    event_id        VARCHAR(20) PRIMARY KEY,   -- dimensão degenerada
    data_key        INTEGER NOT NULL REFERENCES dim_data (data_key),
    user_id         INTEGER NOT NULL REFERENCES dim_usuario (user_id),
    product_id      INTEGER NOT NULL REFERENCES dim_produto (product_id),
    tipo_key        INTEGER NOT NULL REFERENCES dim_tipo_evento (tipo_key),
    ts              BIGINT  NOT NULL,
    quantidade      INTEGER NOT NULL,           -- sempre 1
    valor_evento    DECIMAL(10, 2) NOT NULL,    -- preço visto no evento
    receita         DECIMAL(10, 2) NOT NULL     -- valor_evento se compra, senão 0
);

-- CONSULTA ANALÍTICA
-- Pergunta: em cada mês, quais categorias convertem menos visualizações em compras, e quanto faturam?
SELECT d.ano,
       d.mes,
       p.category,
       SUM(CASE WHEN t.event_type = 'view' THEN f.quantidade ELSE 0 END)     AS visualizacoes,
       SUM(CASE WHEN t.event_type = 'purchase' THEN f.quantidade ELSE 0 END) AS compras,
       ROUND(100.0 * SUM(CASE WHEN t.event_type = 'purchase' THEN f.quantidade ELSE 0 END)
             / NULLIF(SUM(CASE WHEN t.event_type = 'view' THEN f.quantidade ELSE 0 END), 0), 2)
                                                                              AS compras_por_100_views,
       SUM(f.receita)                                                         AS receita
FROM fato_evento f
JOIN dim_data d        ON d.data_key = f.data_key
JOIN dim_produto p     ON p.product_id = f.product_id
JOIN dim_tipo_evento t ON t.tipo_key = f.tipo_key
GROUP BY d.ano, d.mes, p.category
ORDER BY d.ano, d.mes, compras_por_100_views, p.category;
