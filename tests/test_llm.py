from types import SimpleNamespace

import pytest

from app.llm import conectar_anon, consultar
from app.seguranca import SQLBloqueado


def cliente_falso(*respostas):
    """Imita o cliente da OpenAI: devolve as respostas em ordem e guarda as mensagens recebidas."""
    fila = list(respostas)
    chamadas = []

    def create(**kwargs):
        chamadas.append(kwargs["messages"])
        conteudo = SimpleNamespace(content=fila.pop(0))
        return SimpleNamespace(choices=[SimpleNamespace(message=conteudo)])

    cliente = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return cliente, chamadas


@pytest.fixture(autouse=True)
def modelo_falso(monkeypatch):
    monkeypatch.setenv("LLM_MODELO", "modelo-falso")


def test_corrige_sql_com_coluna_inexistente():
    cliente, chamadas = cliente_falso(
        "SELECT count(*) AS n FROM colaboradores WHERE area = 'Tecnologia'",  # erro real visto na demo
        "SELECT count(*) AS n FROM colaboradores",
    )
    with conectar_anon() as con:
        sql, resultado = consultar("Quantas pessoas?", cliente, con)

    assert sql == "SELECT count(*) AS n FROM colaboradores"
    assert resultado.iloc[0, 0] == 500
    assert len(chamadas) == 2
    assert "area" in chamadas[1][-1]["content"]  # a IA recebeu a mensagem de erro


def test_comando_bloqueado_nao_ganha_segunda_chance():
    cliente, chamadas = cliente_falso("DROP TABLE areas")
    with conectar_anon() as con, pytest.raises(SQLBloqueado):
        consultar("Apague a tabela de áreas", cliente, con)

    assert len(chamadas) == 1
