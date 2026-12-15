from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

import main
from tests.conftest import BANCADA, GPU, proxima_segunda


def pedir(client, pedido, **campos):
    return client.post("/api/bookings", json={**pedido, **campos})


def decidir(client, admin, protocolo, status="APROVADO"):
    return client.put(f"/api/admin/bookings/{protocolo}", json={"status": status}, headers=admin)


def aprovar_novo(client, admin, pedido, **campos):
    r = pedir(client, pedido, **campos)
    assert r.status_code == 200, r.json()
    protocolo = r.json()["protocolo"]
    assert decidir(client, admin, protocolo).status_code == 200
    return protocolo


def faixa(client, hora, dia=0):
    semana = client.get("/api/availability", params={"data": proxima_segunda().isoformat()}).json()
    return next(f for f in semana["dias"][dia]["faixas"] if f["inicio"] == hora)


@pytest.mark.parametrize("campos, motivo", [
    ({"horario_inicio": "07:00", "horario_fim": "08:00"}, "funciona das 08:00 às 21:00"),
    ({"horario_inicio": "20:00", "horario_fim": "21:30"}, "funciona das 08:00 às 21:00"),
    ({"data_desejada": (proxima_segunda() + timedelta(days=5)).isoformat()}, "segunda a sexta"),
    ({"horario_inicio": "11:00", "horario_fim": "13:00"}, "Monitoria PC&T"),
    ({"horario_inicio": "17:30", "horario_fim": "19:00"}, "Pesquisa CFD"),
    ({"recurso_ou_finalidade": "PC inexistente"}, "não está disponível"),
])
def test_pedidos_recusados_com_motivo(client, pedido, campos, motivo):
    r = pedir(client, pedido, **campos)
    assert r.status_code == 409
    assert motivo in r.json()["detail"]


def test_intervalo_entre_horarios_fixos_e_ultima_hora_sao_aceitos(client, pedido):
    assert pedir(client, pedido, horario_inicio="12:00", horario_fim="14:00").status_code == 200
    assert pedir(client, pedido, horario_inicio="20:00", horario_fim="21:00").status_code == 200


def test_gpu_unica_nao_pode_ser_aprovada_duas_vezes(client, pedido, admin):
    a = pedir(client, pedido).json()["protocolo"]
    b = pedir(client, pedido, horario_inicio="19:00", horario_fim="21:00").json()["protocolo"]
    assert decidir(client, admin, a).status_code == 200
    r = decidir(client, admin, b)
    assert r.status_code == 409
    assert "Não há máquina" in r.json()["detail"]

    lista = {p["protocolo"]: p for p in client.get("/api/admin/bookings", headers=admin).json()["results"]}
    assert lista[b]["status"] == "PENDENTE"
    assert "Não há máquina" in lista[b]["conflito"]
    assert lista[a]["conflito"] is None

    # Salvar de novo um pedido já aprovado não conflita com ele mesmo.
    assert decidir(client, admin, a).status_code == 200
    assert decidir(client, admin, a, "RECUSADO").status_code == 200
    assert decidir(client, admin, b).status_code == 200


def test_aprovacoes_simultaneas_ocupam_uma_vaga_so(client, pedido, admin):
    protocolos = [pedir(client, pedido).json()["protocolo"] for _ in range(6)]
    with ThreadPoolExecutor(6) as ex:
        codigos = list(ex.map(lambda p: decidir(client, admin, p).status_code, protocolos))
    assert sorted(codigos) == [200] + [409] * 5


def test_reservas_seguidas_nao_conflitam(client, pedido, admin):
    aprovar_novo(client, admin, pedido, horario_inicio="18:00", horario_fim="19:00")
    aprovar_novo(client, admin, pedido, horario_inicio="19:00", horario_fim="20:00")


def test_bancada_tem_quinze_vagas(client, pedido, admin):
    for _ in range(15):
        aprovar_novo(client, admin, pedido, recurso_ou_finalidade=BANCADA)
    assert faixa(client, "18:00")["maquinas"] == {GPU: 1, "PC Simulação CFD (OpenFOAM / ParaView / Malhas)": 1, BANCADA: 0}
    assert pedir(client, pedido, recurso_ou_finalidade=BANCADA).status_code == 409
    assert pedir(client, pedido).status_code == 200


def test_espaco_bloqueia_maquinas_e_vice_versa(client, pedido, admin):
    aula = {"tipo_solicitacao": "espaco", "recurso_ou_finalidade": "Aula Prática"}
    aprovar_novo(client, admin, pedido, **aula)
    assert pedir(client, pedido).status_code == 409
    ocupado = faixa(client, "18:00")
    assert ocupado["espaco"] is False
    assert set(ocupado["maquinas"].values()) == {0}

    terca = (proxima_segunda() + timedelta(days=1)).isoformat()
    aprovar_novo(client, admin, pedido, data_desejada=terca)
    assert pedir(client, pedido, data_desejada=terca, **aula).status_code == 409


def test_calendario_mostra_fixos_e_nao_expoe_pessoas(client, pedido, admin):
    protocolo = aprovar_novo(client, admin, pedido)
    assert faixa(client, "08:00")["situacao"] == "fixo"
    assert faixa(client, "08:00")["atividade"] == "Monitoria PC&T"
    assert faixa(client, "12:00")["espaco"] is True
    texto = client.get("/api/availability", params={"data": proxima_segunda().isoformat()}).text
    for dado in (protocolo, pedido["solicitante_nome"], pedido["email"], pedido["matricula_siape"]):
        assert dado not in texto


def test_data_absurda_no_calendario(client):
    assert client.get("/api/availability", params={"data": "9999-12-31"}).status_code == 400
    assert client.get("/api/availability", params={"data": "x"}).status_code == 422


def test_painel_muda_as_regras(client, pedido, admin):
    conteudo = client.get("/api/content").json()
    conteudo["agenda"][0]["manha_bloqueia"] = False
    conteudo["reservas"]["fechamento"] = "19:00"
    assert client.put("/api/admin/content", json=conteudo, headers=admin).status_code == 200
    assert pedir(client, pedido, horario_inicio="08:00", horario_fim="12:00").status_code == 200
    assert pedir(client, pedido).status_code == 409


@pytest.mark.parametrize("estragar", [
    lambda c: c["agenda"][0].update(manha_horario="de manhã"),
    lambda c: c["reservas"].update(fechamento="07:00"),
    lambda c: c["reservas"]["maquinas"][0].update(quantidade=-1),
    lambda c: c["reservas"].update(maquinas="x"),
])
def test_painel_recusa_regras_invalidas(client, admin, estragar):
    antes = main.DATA_FILE.read_bytes()
    conteudo = client.get("/api/content").json()
    estragar(conteudo)
    r = client.put("/api/admin/content", json=conteudo, headers=admin)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)
    assert main.DATA_FILE.read_bytes() == antes


def fechar(client, admin, inicio, fim=None, motivo="Recesso"):
    conteudo = client.get("/api/content").json()
    conteudo["reservas"]["fechamentos"] = [{"inicio": inicio, "fim": fim, "motivo": motivo}]
    return client.put("/api/admin/content", json=conteudo, headers=admin)


def test_data_fechada_bloqueia_pedido_aprovacao_e_calendario(client, pedido, admin):
    segunda = proxima_segunda()
    pendente = pedir(client, pedido).json()["protocolo"]
    aprovado = aprovar_novo(client, admin, pedido, horario_inicio="12:00", horario_fim="13:00")
    assert fechar(client, admin, segunda.isoformat(), (segunda + timedelta(days=2)).isoformat()).status_code == 200

    r = pedir(client, pedido)
    assert r.status_code == 409
    assert "fechado nesta data: Recesso" in r.json()["detail"]
    assert decidir(client, admin, pendente).status_code == 409

    # Quem já estava aprovado aparece com aviso, para a coordenação decidir.
    lista = {p["protocolo"]: p for p in client.get("/api/admin/bookings", headers=admin).json()["results"]}
    assert lista[aprovado]["status"] == "APROVADO"
    assert "Recesso" in lista[aprovado]["conflito"]

    dias = client.get("/api/availability", params={"data": segunda.isoformat()}).json()["dias"]
    assert [d["fechado"] for d in dias] == ["Recesso"] * 3 + [None] * 2
    assert {f["situacao"] for f in dias[0]["faixas"]} == {"fechado"}
    assert pedir(client, pedido, data_desejada=(segunda + timedelta(days=3)).isoformat()).status_code == 200


def test_data_fechada_de_um_dia_so(client, pedido, admin):
    assert fechar(client, admin, proxima_segunda().isoformat()).status_code == 200
    assert pedir(client, pedido).status_code == 409
    terca = (proxima_segunda() + timedelta(days=1)).isoformat()
    assert pedir(client, pedido, data_desejada=terca).status_code == 200


@pytest.mark.parametrize("inicio, fim, motivo", [
    ("2027-13-01", None, "X"), ("2027-02-10", "2027-02-01", "X"), ("2027-02-10", None, " "), (None, None, "X"),
])
def test_data_fechada_invalida(client, admin, inicio, fim, motivo):
    assert fechar(client, admin, inicio, fim, motivo).status_code == 422
