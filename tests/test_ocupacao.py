from datetime import date, datetime

import pytest

import reservas
from tests.conftest import BANCADA, GPU
from tests.test_reservas import aprovar_novo

CFD = "PC Simulação CFD (OpenFOAM / ParaView / Malhas)"
REGRAS = reservas.carregar_regras({
    "agenda": [{"dia": "Segunda", "manha_horario": "08h00 - 12h00", "manha_atividade": "Monitoria"}],
    "reservas": {"fechamentos": [{"inicio": "2026-12-25", "motivo": "Natal"}]},
})


def reserva(nome, inicio, fim, data="2026-12-14", tipo="maquina"):
    return {"tipo_solicitacao": tipo, "recurso_ou_finalidade": nome, "data_desejada": data,
            "horario_inicio": inicio, "horario_fim": fim, "protocolo": "X"}


def em(texto, *aprovados):
    return reservas.ocupacao(REGRAS, list(aprovados), datetime.fromisoformat(texto))


def test_aberto_conta_so_as_reservas_do_minuto_atual():
    r = em("2026-12-14T14:30", reserva(GPU, "14:00", "15:00"), reserva(BANCADA, "14:00", "14:30"))
    assert r["agora"]["situacao"] == "aberto" and r["agora"]["ate"] == "21:00"
    assert r["agora"]["maquinas"] == {GPU: 0, CFD: 1, BANCADA: 15}
    assert r["dias"][0]["faixas"][0]["inicio"] == "14:00" and r["dias"][0]["faixas"][0]["em_curso"]
    assert (r["proximo"]["data"], r["proximo"]["inicio"]) == ("2026-12-14", "15:00")


def test_atividade_fixa_e_evento_ocupam_tudo():
    r = em("2026-12-14T09:10")
    assert (r["agora"]["situacao"], r["agora"]["atividade"], r["agora"]["ate"]) == ("atividade", "Monitoria", "12:00")
    assert r["proximo"]["inicio"] == "12:00"
    r = em("2026-12-14T16:00", reserva("Reunião", "15:00", "18:00", tipo="espaco"))
    assert (r["agora"]["atividade"], r["agora"]["ate"]) == ("Espaço reservado", "18:00")
    assert not any(r["agora"]["maquinas"].values()) and r["proximo"]["inicio"] == "18:00"


@pytest.mark.parametrize("momento, abre", [
    ("2026-12-14T07:59", ("2026-12-14", "08:00")),
    ("2026-12-14T21:00", ("2026-12-15", "08:00")),
    ("2026-12-14T23:59", ("2026-12-15", "08:00")),
    ("2026-12-19T10:00", ("2026-12-21", "08:00")),
    ("2026-12-24T22:00", ("2026-12-28", "08:00")),
    ("2026-12-25T10:00", ("2026-12-28", "08:00")),
])
def test_fechado_informa_quando_abre(momento, abre):
    r = em(momento)
    assert r["agora"]["situacao"] == "fechado"
    assert (r["abre"]["data"], r["abre"]["hora"]) == abre
    assert len(r["dias"]) == 5
    assert all(date.fromisoformat(d["data"]).weekday() < 5 for d in r["dias"])


def test_recesso_longo_sem_horario_livre():
    regras = reservas.carregar_regras({"reservas": {"fechamentos": [
        {"inicio": "2026-12-01", "fim": "2027-12-31", "motivo": "Reforma"}]}})
    r = reservas.ocupacao(regras, [], datetime(2026, 12, 14, 10))
    assert r["abre"] is None and r["proximo"] is None
    assert {d["fechado"] for d in r["dias"]} == {"Reforma"}


def test_rota_nao_expoe_quem_reservou(client, pedido, admin):
    protocolo = aprovar_novo(client, admin, pedido)
    r = client.get("/api/occupancy")
    assert r.status_code == 200
    for privado in (pedido["solicitante_nome"], pedido["email"], pedido["matricula_siape"], protocolo):
        assert privado not in r.text
