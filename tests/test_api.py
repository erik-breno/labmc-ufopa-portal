import main


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["status"] == "ok"
    assert corpo["ai_configured"] is False


def test_conteudo_publico_nao_expoe_dados_pessoais(client, pedido, admin):
    protocolo = client.post("/api/bookings", json=pedido).json()["protocolo"]
    client.put(f"/api/admin/bookings/{protocolo}", json={"status": "APROVADO"}, headers=admin)

    corpo = client.get("/api/content").json()
    assert "agendamentos" not in corpo
    aprovado = next(a for a in corpo["agendamentos_aprovados"] if a["protocolo"] == protocolo)
    assert aprovado["solicitante_resumo"] == "Maria"
    assert "email" not in aprovado
    assert "matricula_siape" not in aprovado


def test_cria_agendamento_e_consulta_status(client, pedido):
    r = client.post("/api/bookings", json=pedido)
    assert r.status_code == 200
    protocolo = r.json()["protocolo"]
    assert protocolo.startswith("LABMC-")
    assert r.json()["situacao"] == "PENDENTE"

    por_protocolo = client.get(f"/api/bookings/status/{protocolo.lower()}").json()["results"]
    por_matricula = client.get(f"/api/bookings/status/{pedido['matricula_siape']}").json()["results"]
    assert por_protocolo[0]["status"] == "PENDENTE"
    assert por_matricula[0]["protocolo"] == protocolo


def test_tipo_de_agendamento_invalido(client, pedido):
    pedido["tipo_solicitacao"] = "festa"
    assert client.post("/api/bookings", json=pedido).status_code == 400


def test_login_admin(client, admin):
    assert client.post("/api/admin/login").status_code == 401
    assert client.post("/api/admin/login", headers={"x-admin-token": "errada"}).status_code == 401
    assert client.post("/api/admin/login", headers=admin).status_code == 200


def test_painel_desativado_sem_senha_configurada(client, monkeypatch):
    monkeypatch.setattr(main, "ADMIN_PASSWORD", "")
    r = client.post("/api/admin/login", headers={"x-admin-token": ""})
    assert r.status_code == 503


def test_rotas_admin_exigem_senha(client):
    assert client.get("/api/admin/full-content").status_code == 401
    assert client.delete("/api/admin/bookings/LABMC-000000").status_code == 401


def test_admin_aprova_agendamento(client, pedido, admin):
    protocolo = client.post("/api/bookings", json=pedido).json()["protocolo"]
    r = client.put(
        f"/api/admin/bookings/{protocolo}",
        json={"status": "APROVADO", "observacao_admin": "Ok"},
        headers=admin,
    )
    assert r.status_code == 200
    status = client.get(f"/api/bookings/status/{protocolo}").json()["results"][0]
    assert status["status"] == "APROVADO"


def test_chat_sem_chave_da_ia(client):
    assert client.post("/api/chat", json={"message": ""}).status_code == 400
    assert client.post("/api/chat", json={"message": "Qual o horário do laboratório?"}).status_code == 503


def test_paginas(client):
    assert client.get("/").status_code == 200
    assert client.get("/admin").status_code == 200
