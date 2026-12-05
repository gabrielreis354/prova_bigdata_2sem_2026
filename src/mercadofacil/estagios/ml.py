"""Árvore de decisão com a configuração fixada pelo enunciado."""
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from mercadofacil.saida import gravar_json

FEATURES = ["price", "price_ratio", "user_bucket"]  # event_type_idx vazaria o rótulo
ROTULO = "converteu"


def executar(entrada, saida):
    dados = pd.read_parquet(entrada)
    x_treino, x_teste, y_treino, y_teste = train_test_split(
        dados[FEATURES], dados[ROTULO], test_size=0.3, random_state=42, shuffle=True
    )
    modelo = DecisionTreeClassifier(random_state=42).fit(x_treino, y_treino)
    gravar_json(saida, {"accuracy": round(float(modelo.score(x_teste, y_teste)), 4)})
