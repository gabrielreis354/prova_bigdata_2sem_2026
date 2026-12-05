"""ml, nlp, dw e viz."""
import json

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from conftest import AMOSTRA, estagio, executar

POS = set("excelente adorei recomendo otima rapida satisfeito perfeito funcionou bem gostei muito bastante super qualidade".split())
NEG = set("pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda".split())


def test_ml(tmp_path):
    df = pd.read_parquet(AMOSTRA / "features.parquet")
    a, b, c, d = train_test_split(df[["price", "price_ratio", "user_bucket"]], df["converteu"],
                                  test_size=0.3, random_state=42, shuffle=True)
    esperado = round(DecisionTreeClassifier(random_state=42).fit(a, c).score(b, d), 4)
    obtido = estagio("ml", AMOSTRA / "features.parquet", tmp_path / "ml_metrics.json")
    assert json.loads(obtido) == {"accuracy": esperado}


def rotulo(texto):
    t = texto.split()
    p, n = sum(x in POS for x in t), sum(x in NEG for x in t)
    return len(t), "pos" if p > n else "neg" if n > p else "neu"


def test_nlp(tmp_path, reviews):
    linhas = [f"{r['review_id']},{rotulo(r['text'])[0]},{rotulo(r['text'])[1]}"
              for r in sorted(reviews, key=lambda r: r["review_id"])]
    obtido = estagio("nlp", AMOSTRA / "reviews.jsonl", tmp_path / "sentiment.csv")
    assert obtido == "".join(f"{l}\n" for l in ["review_id,tokens,sentiment", *linhas])


def test_nlp_conta_repeticoes_empate_e_texto_vazio(tmp_path):
    textos = {"r3": "", "r1": "ruim ruim bem", "r2": "bem  nao"}
    (tmp_path / "r.jsonl").write_text(
        "".join(json.dumps({"review_id": k, "text": v}) + "\n" for k, v in textos.items()), "utf-8")
    obtido = estagio("nlp", tmp_path / "r.jsonl", tmp_path / "s.csv")
    assert obtido == "review_id,tokens,sentiment\nr1,3,neg\nr2,2,neu\nr3,0,neu\n"


def test_dw_top5_com_desempate_e_ordem_numerica(tmp_path):
    (tmp_path / "e.csv").write_text(
        "category,revenue\ng,9.00\nf,1.00\ne,100.00\nd,20.00\nc,20.00\nb,3.00\n", "utf-8")
    obtido = estagio("dw", tmp_path / "e.csv", tmp_path / "t.csv")
    assert obtido == "category,revenue,rank\ne,100.00,1\nc,20.00,2\nd,20.00,3\ng,9.00,4\nb,3.00,5\n"


def test_dw_menos_de_cinco(tmp_path):
    (tmp_path / "e.csv").write_text("category,revenue\na,1.50\n", "utf-8")
    assert estagio("dw", tmp_path / "e.csv", tmp_path / "t.csv") == "category,revenue,rank\na,1.50,1\n"


def test_viz(tmp_path):
    (tmp_path / "t.csv").write_text("category,revenue,rank\nb,1.00,2\na,2.00,1\n", "utf-8")
    obtido = estagio("viz", tmp_path / "t.csv", tmp_path / "d.csv")
    assert obtido == "category,revenue,rank,pct_share\na,2.00,1,66.67\nb,1.00,2,33.33\n"


def test_viz_cabecalho_errado_falha(tmp_path):
    (tmp_path / "t.csv").write_text("x,y\n1,2\n", "utf-8")
    r = executar("viz", "--input", tmp_path / "t.csv", "--output", tmp_path / "d.csv")
    assert r.returncode != 0
