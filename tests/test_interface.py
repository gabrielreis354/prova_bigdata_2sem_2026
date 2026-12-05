from conftest import AMOSTRA, executar


def test_estagio_desconhecido_falha(tmp_path):
    r = executar("inexistente", "--input", AMOSTRA, "--output", tmp_path / "x")
    assert r.returncode != 0
    assert "inexistente" in r.stderr


def test_entrada_inexistente_falha_sem_gravar_saida(tmp_path):
    saida = tmp_path / "wordcount.csv"
    r = executar("wordcount", "--input", tmp_path / "nada.txt", "--output", saida)
    assert r.returncode != 0
    assert "nada.txt" in r.stderr
    assert not saida.exists()


def test_sem_output_falha():
    r = executar("wordcount", "--input", AMOSTRA / "titles.txt")
    assert r.returncode != 0
    assert "--output" in r.stderr


def test_sem_argumentos_falha():
    assert executar().returncode != 0


def test_funciona_de_outro_diretorio_com_caminhos_relativos(tmp_path):
    (tmp_path / "t.txt").write_text("b a b\n", "utf-8")
    r = executar("wordcount", "--input", "t.txt", "--output", "sub/w.csv", cwd=tmp_path)
    assert r.returncode == 0, r.stderr[-3000:]
    assert (tmp_path / "sub" / "w.csv").read_bytes() == b"word,count\nb,2\na,1\n"


def test_falha_de_execucao_retorna_erro(tmp_path):
    ruim = tmp_path / "products.json"
    ruim.write_text("{isto nao e json", "utf-8")
    saida = tmp_path / "catalog_query.json"
    r = executar("nosql", "--input", ruim, "--output", saida)
    assert r.returncode != 0
    assert not saida.exists()
