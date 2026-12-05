"""Quantidade de produtos por categoria no modelo de documento."""
from mercadofacil.catalogo import ColecaoDocumentos, parse
from mercadofacil.saida import gravar_json


def executar(entrada, saida):
    colecao = ColecaoDocumentos(parse(entrada.read_text("utf-8")))
    gravar_json(saida, colecao.contar_por("category"))
