"""Scripts da nuvem com ``aws`` e ``terraform`` falsos: nada acessa a AWS."""
import os
import subprocess

import pytest

from conftest import RAIZ

SCRIPTS = RAIZ / "aws-lab" / "scripts"
LAB = "arn:aws:sts::000000000000:assumed-role/voclabs/user123"

AWS_FALSO = """#!/usr/bin/env bash
echo "$*" >> "$REGISTRO"
case "$*" in
  "sts get-caller-identity"*) echo "$ARN" ;;
  "configure get region"*) echo "$REGIAO_CONFIGURADA" ;;
  "glue start-job-run"*) echo "jr_1" ;;
  "glue get-job-run"*)
    if [ "$ESTADO" = SEM_REDE ]; then echo "Could not connect to the endpoint URL" >&2; exit 255; fi
    printf '%s\\t60\\tNone\\n' "$ESTADO" ;;
esac
"""


@pytest.fixture
def rodar(tmp_path):
    for nome, texto in (("aws", AWS_FALSO), ("terraform", "#!/usr/bin/env bash\necho recurso\n")):
        (tmp_path / nome).write_text(texto, "utf-8")
        (tmp_path / nome).chmod(0o755)

    def _rodar(script, *args, arn=LAB, regiao="us-east-1", estado="SUCCEEDED"):
        ambiente = {k: v for k, v in os.environ.items() if not k.startswith("AWS_")}
        ambiente.update(PATH=f"{tmp_path}:{os.environ['PATH']}", REGISTRO=str(tmp_path / "chamadas"),
                        ARN=arn, REGIAO_CONFIGURADA=regiao, ESTADO=estado, INTERVALO="0")
        r = subprocess.run(["bash", str(SCRIPTS / script), *args], env=ambiente,
                           capture_output=True, text=True, timeout=60)
        chamadas = (tmp_path / "chamadas")
        r.chamadas = chamadas.read_text("utf-8") if chamadas.exists() else ""
        return r

    return _rodar


@pytest.mark.parametrize("arn,regiao", [
    ("arn:aws:iam::000000000000:root", "us-east-1"),
    ("arn:aws:iam::000000000000:user/pessoal", "us-east-1"),
    (LAB, "sa-east-1"),
], ids=["root", "conta-fora-do-lab", "outra-regiao"])
def test_trava_impede_qualquer_acao(rodar, arn, regiao):
    r = rodar("rodar_job.sh", arn=arn, regiao=regiao)
    assert r.returncode == 3, r.stderr
    assert "ABORTADO" in r.stderr
    assert "glue" not in r.chamadas


@pytest.mark.parametrize("estado,codigo,texto", [
    ("SUCCEEDED", 0, "SUCCEEDED"),
    ("FAILED", 1, "FALHA NO JOB"),
    ("SEM_REDE", 2, "FALHA DE CONEXAO"),
])
def test_job_distingue_falha_do_job_de_falha_de_rede(rodar, estado, codigo, texto):
    r = rodar("rodar_job.sh", estado=estado)
    assert r.returncode == codigo, r.stdout + r.stderr
    assert texto in r.stdout + r.stderr


def test_job_retoma_execucao_sem_iniciar_outra(rodar):
    r = rodar("rodar_job.sh", "jr_anterior")
    assert r.returncode == 0, r.stderr
    assert "start-job-run" not in r.chamadas
    assert "jr_anterior" in r.chamadas


@pytest.mark.parametrize("script", sorted(p.name for p in SCRIPTS.glob("*.sh")))
def test_sintaxe(script):
    assert subprocess.run(["bash", "-n", str(SCRIPTS / script)]).returncode == 0
