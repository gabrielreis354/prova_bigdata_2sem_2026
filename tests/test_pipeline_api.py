import json
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import pytest

from conftest import AMOSTRA, RAIZ, estagio, executar


def test_pipeline_resume_os_estagios(resultados, tmp_path):
    resumo = json.loads((resultados / "pipeline_summary.json").read_text("utf-8"))
    assert sorted(resumo) == ["categorias_ranqueadas", "event_counts", "ml_accuracy",
                              "products_por_categoria", "sentiment_counts", "top_category",
                              "usuarios_com_receita"]
    contagem = estagio("stream", AMOSTRA / "events.jsonl", tmp_path / "c.csv").splitlines()[1:]
    assert resumo["event_counts"] == {t: int(c) for t, c in (l.split(",") for l in contagem)}
    usuarios = estagio("rdd", AMOSTRA / "events.jsonl", tmp_path / "u.csv").splitlines()[1:]
    assert resumo["usuarios_com_receita"] == len(usuarios)
    top = (resultados / "top_categories.csv").read_text("utf-8").splitlines()[1:]
    assert resumo["categorias_ranqueadas"] == [l.split(",")[0] for l in top]
    assert resumo["top_category"] == resumo["categorias_ranqueadas"][0]
    assert sorted(resumo["sentiment_counts"]) == ["neg", "neu", "pos"]
    assert sum(resumo["sentiment_counts"].values()) == 15


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def api(resultados):
    porta = porta_livre()
    p = subprocess.Popen([str(RAIZ / "run.sh"), "api", "--input", str(resultados), "--port", str(porta)])
    base = f"http://127.0.0.1:{porta}"
    limite = time.time() + 30
    while True:
        try:
            urllib.request.urlopen(base + "/health", timeout=1)
            break
        except OSError:
            assert p.poll() is None and time.time() < limite, "API não ficou pronta"
            time.sleep(0.2)
    yield base, porta
    p.send_signal(signal.SIGTERM)
    assert p.wait(timeout=10) == 0


def pedir(url, metodo="GET", corpo=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method=metodo, data=corpo), timeout=5) as r:
            return r.status, r.read().decode("utf-8"), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8"), e.headers


def linhas(caminho):
    cab, *resto = caminho.read_text("utf-8").splitlines()
    return [dict(zip(cab.split(","), l.split(","))) for l in resto]


def test_health(api):
    status, corpo, cab = pedir(api[0] + "/health")
    assert (status, corpo) == (200, '{"status": "ok"}')
    assert cab["Content-Type"] == "application/json; charset=utf-8"


def test_receita_por_categoria(api, resultados):
    esperado = sorted(linhas(resultados / "revenue_by_category.csv"), key=lambda l: l["category"])
    status, corpo, _ = pedir(api[0] + "/receita-por-categoria")
    assert status == 200 and json.loads(corpo) == esperado
    um = esperado[0]
    status, corpo, _ = pedir(api[0] + "/receita-por-categoria/" + quote(um["category"]))
    assert status == 200 and json.loads(corpo) == um


def test_top_categorias_e_resumo(api, resultados):
    esperado = [{**l, "rank": int(l["rank"])} for l in linhas(resultados / "dashboard_dataset.csv")]
    _, corpo, _ = pedir(api[0] + "/top-categorias")
    assert json.loads(corpo) == esperado
    assert corpo.index('"category"') < corpo.index('"pct_share"') < corpo.index('"rank"')
    _, corpo, _ = pedir(api[0] + "/resumo")
    assert json.loads(corpo) == json.loads((resultados / "pipeline_summary.json").read_text("utf-8"))


@pytest.mark.parametrize("metodo,caminho,esperado", [
    ("GET", "/receita-por-categoria/nao-existe", 404),
    ("GET", "/nada", 404),
    ("POST", "/nada", 404),
    ("POST", "/health", 405),
    ("PUT", "/resumo", 405),
    ("DELETE", "/top-categorias", 405),
    ("PATCH", "/receita-por-categoria/livros", 405),
    ("OPTIONS", "/health", 405),
    ("QUALQUER", "/health", 405),
])
def test_erros(api, metodo, caminho, esperado):
    status, corpo, _ = pedir(api[0] + caminho, metodo, b"x" if metodo == "POST" else None)
    assert status == esperado
    assert json.loads(corpo)["erro"]


def requisicao_crua(porta, dados):
    with socket.create_connection(("127.0.0.1", porta), timeout=15) as s:
        s.sendall(dados)
        resposta = b"".join(iter(lambda: s.recv(4096), b""))
    cabecalho, _, corpo = resposta.partition(b"\r\n\r\n")
    return cabecalho.decode("latin-1"), corpo.decode("utf-8")


@pytest.mark.parametrize("dados,status", [
    (b"POST /health HTTP/1.1\r\nContent-Length: abc\r\n\r\n", 400),
    (b"POST /health HTTP/1.1\r\nContent-Length: -1\r\n\r\n", 400),
    (b"GET /" + b"a" * 65532, 414),  # exatamente o necessário para estourar o limite da linha
    (b"GET /health HTTP/9.9\r\n\r\n", 505),
], ids=["content-length-texto", "content-length-negativo", "url-longa", "versao-http"])
def test_erros_do_proprio_http_respondem_json(api, dados, status):
    cabecalho, corpo = requisicao_crua(api[1], dados)
    assert cabecalho.split()[1] == str(status), cabecalho
    assert "Content-Type: application/json; charset=utf-8" in cabecalho
    assert json.loads(corpo)["erro"]


def test_cliente_lento_nao_bloqueia_os_demais(api):
    base, porta = api
    with socket.create_connection(("127.0.0.1", porta)) as lento:
        lento.sendall(b"GET /health HTTP/1.1\r\n")  # requisição incompleta
        with ThreadPoolExecutor(20) as ex:
            assert set(ex.map(lambda _: pedir(base + "/health")[0], range(100))) == {200}


def test_api_sem_arquivos_falha(tmp_path):
    r = executar("api", "--input", tmp_path, "--port", porta_livre())
    assert r.returncode != 0
    assert "revenue_by_category.csv" in r.stderr


def test_nao_trava_quando_ninguem_le_o_stderr(resultados):
    porta = porta_livre()
    p = subprocess.Popen([str(RAIZ / "run.sh"), "api", "--input", str(resultados), "--port", str(porta)],
                         stderr=subprocess.PIPE)
    try:
        url = f"http://127.0.0.1:{porta}/health"
        limite = time.time() + 30
        while True:
            try:
                urllib.request.urlopen(url, timeout=1)
                break
            except OSError:
                assert time.time() < limite, "API não ficou pronta"
                time.sleep(0.2)
        for _ in range(1500):  # o suficiente para encher o buffer do pipe com log por requisição
            urllib.request.urlopen(url, timeout=3).read()
    finally:
        p.kill()
        p.communicate()
