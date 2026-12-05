"""Catálogo no modelo NoSQL de documento: parser, printer e coleção."""
import json
import math
from collections import Counter

CAMPOS = ("product_id", "category", "brand", "price", "title")


def _inteiro(valor) -> int:
    if isinstance(valor, bool) or (isinstance(valor, float) and not valor.is_integer()):
        raise ValueError(f"product_id inválido: {valor!r}")
    return int(valor)


def _preco(valor) -> float:
    if isinstance(valor, bool):
        raise ValueError(f"price inválido: {valor!r}")
    numero = float(valor)
    if not math.isfinite(numero):
        raise ValueError(f"price inválido: {valor!r}")
    return numero


def _normalizar(bruto) -> dict:
    if not isinstance(bruto, dict) or any(bruto.get(c) is None for c in CAMPOS):
        raise ValueError(f"documento sem os campos obrigatórios: {bruto!r}")
    documento = {c: bruto[c] for c in CAMPOS}
    documento["product_id"] = _inteiro(documento["product_id"])
    documento["price"] = _preco(documento["price"])
    return documento


def parse(texto: str) -> list:
    """Lê um array JSON de produtos e devolve documentos normalizados."""
    dados = json.loads(texto)
    if not isinstance(dados, list):
        raise ValueError("o catálogo deve ser um array JSON")
    return [_normalizar(item) for item in dados]


def print_catalogo(documentos: list) -> str:
    """Serializa os documentos preservando a ordem dos campos."""
    return json.dumps([{c: d[c] for c in CAMPOS} for d in documentos], ensure_ascii=False)


class ColecaoDocumentos:
    """Coleção de documentos endereçados pela chave ``product_id``."""

    def __init__(self, documentos):
        self._por_id = {}
        for documento in documentos:
            chave = documento["product_id"]
            if chave in self._por_id:
                raise ValueError(f"chave duplicada: product_id={chave}")
            self._por_id[chave] = documento

    def buscar(self, product_id: int):
        return self._por_id.get(product_id)

    def contar_por(self, campo: str) -> dict:
        """Agregação por grupo (equivale a ``$group`` com ``$sum: 1``)."""
        return dict(sorted(Counter(d[campo] for d in self._por_id.values()).items()))
