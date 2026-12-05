import json
from collections import Counter

import pytest
from hypothesis import given, strategies as st

from conftest import AMOSTRA, estagio
from mercadofacil.catalogo import ColecaoDocumentos, parse, print_catalogo

CAMPOS = ["product_id", "category", "brand", "price", "title"]
texto = st.text(max_size=20)
numero = st.one_of(st.integers(0, 10**9), st.floats(0, 1e9, allow_nan=False))
produto = st.fixed_dictionaries({
    "title": texto, "price": st.one_of(numero, numero.map(str)),
    "brand": texto, "category": texto,
    "product_id": st.one_of(st.integers(0, 10**12), st.integers(0, 10**12).map(str)),
})


@given(st.lists(produto, max_size=8))
def test_round_trip(catalogo):
    x = json.dumps(catalogo)
    assert parse(print_catalogo(parse(x))) == parse(x)


def test_parse_normaliza_tipos_e_ordem():
    [doc] = parse('[{"title":"t","price":"10","brand":"b","category":"c","product_id":"7"}]')
    assert list(doc) == CAMPOS
    assert (type(doc["product_id"]), type(doc["price"])) == (int, float)


@pytest.mark.parametrize("ruim", [
    '{"a":1}',
    '[{"product_id":1}]',
    '[{"product_id":1.5,"category":"c","brand":"b","price":1,"title":"t"}]',
    '[{"product_id":1,"category":"c","brand":"b","price":"NaN","title":"t"}]',
])
def test_parse_rejeita_catalogo_invalido(ruim):
    with pytest.raises(ValueError):
        parse(ruim)


def doc(i, categoria):
    return {"product_id": i, "category": categoria, "brand": "b", "price": 1.0, "title": "t"}


def test_agregacao_por_campo():
    colecao = ColecaoDocumentos([doc(1, "x"), doc(2, "y"), doc(3, "x")])
    assert colecao.contar_por("category") == {"x": 2, "y": 1}
    assert colecao.buscar(2)["category"] == "y"


def test_chave_duplicada_e_rejeitada():
    with pytest.raises(ValueError):
        ColecaoDocumentos([doc(1, "x"), doc(1, "y")])


def test_estagio_nosql(tmp_path, produtos):
    esperado = dict(sorted(Counter(p["category"] for p in produtos).items()))
    obtido = estagio("nosql", AMOSTRA / "products.json", tmp_path / "catalog_query.json")
    assert json.loads(obtido) == esperado
    assert list(json.loads(obtido)) == list(esperado)
