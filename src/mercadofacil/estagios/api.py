"""API HTTP somente de leitura sobre os resultados do pipeline."""
import json
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from mercadofacil.saida import ler_csv

PREFIXO_CATEGORIA = "/receita-por-categoria/"


def carregar(diretorio: Path) -> dict:
    """Lê os quatro arquivos uma única vez e monta as respostas."""
    receita = sorted(
        ler_csv(diretorio / "revenue_by_category.csv", ["category", "revenue"]),
        key=lambda l: l["category"],
    )
    ler_csv(diretorio / "top_categories.csv", ["category", "revenue", "rank"])
    painel = ler_csv(diretorio / "dashboard_dataset.csv", ["category", "revenue", "rank", "pct_share"])
    painel = sorted(({**l, "rank": int(l["rank"])} for l in painel), key=lambda l: l["rank"])
    resumo = json.loads((diretorio / "pipeline_summary.json").read_text("utf-8"))
    rotas = {
        "/health": {"status": "ok"},
        "/receita-por-categoria": receita,
        "/top-categorias": painel,
        "/resumo": resumo,
    }
    rotas.update({PREFIXO_CATEGORIA + l["category"]: l for l in receita})
    return rotas


def responder(rotas: dict, metodo: str, caminho: str):
    """Devolve (status, corpo) para uma requisição."""
    categoria = caminho.startswith(PREFIXO_CATEGORIA)
    if caminho not in rotas and not categoria:
        return 404, {"erro": f"caminho inexistente: {caminho}"}
    if metodo != "GET":
        return 405, {"erro": f"método não permitido: {metodo}"}
    if caminho not in rotas:
        return 404, {"erro": f"categoria inexistente: {caminho[len(PREFIXO_CATEGORIA):]}"}
    return 200, rotas[caminho]


def tamanho_do_corpo(valor) -> int:
    """Interpreta o ``Content-Length``; levanta ``ValueError`` se for inválido."""
    tamanho = int(valor or 0)
    if tamanho < 0:
        raise ValueError(valor)
    return tamanho


def criar_manipulador(rotas: dict):
    class Manipulador(BaseHTTPRequestHandler):
        timeout = 10  # libera a thread de um cliente que parou de enviar

        def log_request(self, *args):
            """Sem log por requisição: um stderr que ninguém lê travaria o serviço."""

        def __getattr__(self, nome):
            # qualquer verbo HTTP cai no mesmo tratamento (405 em vez de 501)
            if nome.startswith("do_"):
                return self._tratar
            raise AttributeError(nome)

        def send_error(self, code, message=None, explain=None):
            """Erros detectados pelo próprio servidor HTTP também saem em JSON."""
            self.close_connection = True
            self.request_version = self.protocol_version  # sem isso, sairia sem cabeçalhos
            self._enviar(int(code), {"erro": message or self.responses[code][0]})

        def _tratar(self):
            try:
                tamanho = tamanho_do_corpo(self.headers.get("Content-Length"))
            except ValueError:
                self.send_error(400, "Content-Length inválido")
                return
            self.rfile.read(tamanho)
            self._enviar(*responder(rotas, self.command, unquote(urlsplit(self.path).path)))

        def _enviar(self, status, corpo):
            dados = json.dumps(corpo, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(dados)))
            if status == 405:
                self.send_header("Allow", "GET")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(dados)

    return Manipulador


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def servir(diretorio: Path, porta: int) -> None:
    rotas = carregar(diretorio)

    def encerrar(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, encerrar)
    with Servidor(("0.0.0.0", porta), criar_manipulador(rotas)) as servidor:
        print(f"API em http://0.0.0.0:{porta}", file=sys.stderr, flush=True)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            pass
