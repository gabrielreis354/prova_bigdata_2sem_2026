"""Interface de Execução: valida os argumentos e despacha para o estágio."""
import argparse
import importlib
import sys
from pathlib import Path

ESTAGIOS = ("wordcount", "stream", "nosql", "rdd", "sql", "ml", "nlp", "dw", "viz", "pipeline", "api")


def _argumentos(argv):
    p = argparse.ArgumentParser(prog="run.sh")
    p.add_argument("estagio", choices=ESTAGIOS)
    p.add_argument("--input", required=True, type=Path, help="arquivo ou diretório de entrada")
    p.add_argument("--output", type=Path, help="arquivo de saída (todos, exceto api)")
    p.add_argument("--port", type=int, default=8000, help="porta da api")
    args = p.parse_args(argv)
    if args.estagio != "api" and args.output is None:
        p.error("o argumento --output é obrigatório")
    return args


def main(argv=None) -> int:
    args = _argumentos(argv)
    try:
        if not args.input.exists():
            raise FileNotFoundError(f"entrada inexistente: {args.input}")
        # importação tardia: a api e o nosql não precisam carregar o Spark
        modulo = importlib.import_module(f"mercadofacil.estagios.{args.estagio}")
        entrada = args.input.resolve()
        if args.estagio == "api":
            modulo.servir(entrada, args.port)
        else:
            modulo.executar(entrada, args.output.resolve())
    except Exception as erro:  # fronteira do programa: qualquer falha vira código != 0
        print(f"erro: {erro}", file=sys.stderr)
        return 1
    finally:
        if "mercadofacil.spark" in sys.modules:
            sys.modules["mercadofacil.spark"].encerrar()
    return 0
