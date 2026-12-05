import json
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
AMOSTRA = RAIZ / "data" / "amostra"


def executar(*args, cwd=None):
    """Executa o run.sh como a correção faz: processo separado."""
    return subprocess.run(
        [str(RAIZ / "run.sh"), *map(str, args)],
        cwd=cwd, capture_output=True, text=True, timeout=300,
    )


def estagio(nome, entrada, saida):
    r = executar(nome, "--input", entrada, "--output", saida)
    assert r.returncode == 0, r.stderr[-3000:]
    return Path(saida).read_bytes().decode("utf-8")


def ler_jsonl(caminho):
    return [json.loads(l) for l in Path(caminho).read_text("utf-8").splitlines()]


@pytest.fixture(scope="session")
def eventos():
    return ler_jsonl(AMOSTRA / "events.jsonl")


@pytest.fixture(scope="session")
def produtos():
    return json.loads((AMOSTRA / "products.json").read_text("utf-8"))


@pytest.fixture(scope="session")
def reviews():
    return ler_jsonl(AMOSTRA / "reviews.jsonl")


@pytest.fixture(scope="session")
def resultados(tmp_path_factory):
    """Cadeia sql -> dw -> viz + pipeline no mesmo diretório (entrada da API)."""
    d = tmp_path_factory.mktemp("resultados")
    estagio("sql", AMOSTRA, d / "revenue_by_category.csv")
    estagio("dw", d / "revenue_by_category.csv", d / "top_categories.csv")
    estagio("viz", d / "top_categories.csv", d / "dashboard_dataset.csv")
    estagio("pipeline", AMOSTRA, d / "pipeline_summary.json")
    return d
