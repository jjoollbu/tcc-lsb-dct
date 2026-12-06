"""O commit gravado na coleta registra alterações sem commit, sem impedir a execução."""
import subprocess

import coleta


def _git(pasta, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=pasta,
                   check=True, capture_output=True)


def test_commit_marca_alteracoes_sem_bloquear(tmp_path, monkeypatch):
    (tmp_path / "config.toml").write_text("a = 1\n")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "x")
    monkeypatch.setattr(coleta, "RAIZ", tmp_path)

    limpo = coleta.commit_atual()
    assert len(limpo) == 40 and "+" not in limpo

    (tmp_path / "config.toml").write_text("a = 2\n")
    assert coleta.commit_atual() == f"{limpo}+alteracoes"
