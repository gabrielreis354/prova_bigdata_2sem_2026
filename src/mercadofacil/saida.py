"""Escrita das saídas no formato do contrato, sempre em um único arquivo."""
import csv
import io
import json
import os
from pathlib import Path


def _gravar(caminho: Path, texto: str) -> None:
    # grava em temporário e renomeia: uma falha nunca deixa saída pela metade
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + ".tmp")
    temporario.write_bytes(texto.encode("utf-8"))
    os.replace(temporario, caminho)


def gravar_csv(caminho: Path, cabecalho, linhas) -> None:
    buffer = io.StringIO()
    escritor = csv.writer(buffer, lineterminator="\n")
    escritor.writerow(cabecalho)
    escritor.writerows(linhas)
    _gravar(caminho, buffer.getvalue())


def gravar_json(caminho: Path, objeto) -> None:
    _gravar(caminho, json.dumps(objeto, ensure_ascii=False, sort_keys=True) + "\n")


def ler_csv(caminho: Path, cabecalho) -> list:
    with open(caminho, encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        if leitor.fieldnames != list(cabecalho):
            raise ValueError(f"{caminho.name}: cabeçalho esperado {','.join(cabecalho)}")
        return list(leitor)


def duas_casas(valor) -> str:
    return f"{valor:.2f}"
