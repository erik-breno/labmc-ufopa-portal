import re

import pytest
from sqlalchemy import create_engine

import limites
import main
import storage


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
    [aprovado] = corpo["agendamentos_aprovados"]
    assert set(aprovado) == {
        "tipo_solicitacao", "recurso_ou_finalidade", "data_desejada", "horario_inicio", "horario_fim",
    }


def test_agendamento_nao_vai_para_o_json_nem_para_o_github(client, pedido, admin, monkeypatch):
    enviados = []

    async def github_falso(**kwargs):
        enviados.append(kwargs)
        return True

    monkeypatch.setattr(main, "github_upsert_file", github_falso)
    antes = main.DATA_FILE.read_bytes()
    protocolo = client.post("/api/bookings", json=pedido).json()["protocolo"]
    client.put(f"/api/admin/bookings/{protocolo}", json={"status": "APROVADO"}, headers=admin)
    assert enviados == []
    assert main.DATA_FILE.read_bytes() == antes


def test_salvar_conteudo_pelo_painel_preserva_agendamentos(client, pedido, admin):
    protocolo = client.post("/api/bookings", json=pedido).json()["protocolo"]
    client.put(f"/api/admin/bookings/{protocolo}", json={"status": "APROVADO"}, headers=admin)

    # Mesmo fluxo do admin.html: lê o conteúdo público e grava tudo de volta.
    conteudo = client.get("/api/content").json()
    assert client.put("/api/admin/content", json=conteudo, headers=admin).status_code == 200

    lista = client.get("/api/admin/bookings", headers=admin).json()["results"]
    assert [b["protocolo"] for b in lista] == [protocolo]
    salvo = main.DATA_FILE.read_text(encoding="utf-8")
    assert "agendamentos" not in salvo
    assert "disponivel" not in salvo


def test_cria_agendamento_e_consulta_status(client, pedido):
    r = client.post("/api/bookings", json=pedido)
    assert r.status_code == 200
    protocolo = r.json()["protocolo"]
    assert protocolo.startswith("LABMC-")
    assert r.json()["situacao"] == "PENDENTE"

    [encontrado] = client.get(f"/api/bookings/status/{protocolo.lower()}").json()["results"]
    assert encontrado["status"] == "PENDENTE"
    assert "solicitante_nome" not in encontrado


def test_matricula_nao_revela_agendamentos(client, pedido):
    client.post("/api/bookings", json=pedido)
    assert client.get(f"/api/bookings/status/{pedido['matricula_siape']}").json()["results"] == []


@pytest.mark.parametrize("campos", [
    {"tipo_solicitacao": "festa"},
    {"email": "nada"},
    {"data_desejada": "1999-99-99"},
    {"data_desejada": "2020-01-01"},
    {"horario_inicio": "18:00", "horario_fim": "08:00"},
    {"solicitante_nome": "   "},
])
def test_agendamento_invalido(client, pedido, campos):
    assert client.post("/api/bookings", json={**pedido, **campos}).status_code == 422


def test_render_sem_banco_recusa_em_vez_de_perder(client, pedido, monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    assert client.post("/api/bookings", json=pedido).status_code == 503
    assert client.get("/api/content").status_code == 200


def test_site_continua_no_ar_com_banco_fora(client, pedido, tmp_path):
    storage.usar_engine(None)
    storage._engine = create_engine(f"sqlite:///{(tmp_path / 'nao' / 'existe.db').as_posix()}")
    assert client.get("/api/content").status_code == 200
    assert client.post("/api/bookings", json=pedido).status_code == 503


def test_mensagem_de_contato_chega_ao_painel(client, admin):
    msg = {"nome": "Ana", "email": "ana@exemplo.com", "assunto": "IC", "mensagem": "Olá"}
    assert client.post("/api/contact", json=msg).status_code == 200
    [recebida] = client.get("/api/admin/messages", headers=admin).json()["results"]
    assert recebida["mensagem"] == "Olá"
    assert client.delete(f"/api/admin/messages/{recebida['id']}", headers=admin).status_code == 200
    assert client.get("/api/admin/messages", headers=admin).json()["results"] == []


def test_documento_so_fica_disponivel_se_o_arquivo_existe(client, admin):
    def regimento():
        docs = client.get("/api/content").json()["documentos"]
        return [d for d in docs if d["arquivo_pdf"].endswith("/regimento-labmc.pdf")]

    assert [d["disponivel"] for d in regimento()] == [False]
    r = client.post("/api/admin/upload-doc", headers=admin, files={"file": ("regimento-labmc.pdf", b"%PDF-1.4")})
    assert r.status_code == 200
    assert [(d["titulo"], d["disponivel"]) for d in regimento()] == [("Regimento Interno do LabMC", True)]


def test_login_bloqueia_forca_bruta_em_qualquer_rota_admin(client, admin):
    for _ in range(10):
        assert client.get("/api/admin/bookings", headers={"x-admin-token": "errada"}).status_code == 401
    assert client.post("/api/admin/login", headers=admin).status_code == 429


def test_chat_tem_limite_diario(client, monkeypatch):
    monkeypatch.setattr(main, "GEMINI_API_KEY", "chave-falsa")
    monkeypatch.setattr(limites.chat_total, "maximo", 0)
    assert client.post("/api/chat", json={"message": "Oi"}).status_code == 429


def test_login_admin(client, admin):
    assert client.post("/api/admin/login").status_code == 401
    assert client.post("/api/admin/login", headers={"x-admin-token": "errada"}).status_code == 401
    assert client.post("/api/admin/login", headers=admin).status_code == 200


def test_painel_desativado_sem_senha_configurada(client, monkeypatch):
    monkeypatch.setattr(main, "ADMIN_PASSWORD", "")
    r = client.post("/api/admin/login", headers={"x-admin-token": ""})
    assert r.status_code == 503


def test_rotas_admin_exigem_senha(client):
    for rota in ("bookings", "messages"):
        assert client.get(f"/api/admin/{rota}").status_code == 401
    assert client.put("/api/admin/content", json={}).status_code == 401
    assert client.post("/api/admin/upload-doc", files={"file": ("a.txt", b"a")}).status_code == 401
    assert client.delete("/api/admin/docs/a.txt").status_code == 401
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


@pytest.mark.parametrize("rota", ["/", "/admin"])
def test_arquivos_das_paginas_existem_e_ficam_em_cache(client, rota):
    html = client.get(rota).text
    arquivos = set(re.findall(r"/static/(?:css|assets)/[^\s\"'`)]+", html))
    assert any("site.css" in a for a in arquivos)
    for arquivo in arquivos:
        assert "?v=" in arquivo
        r = client.get(arquivo)
        assert r.status_code == 200, arquivo
        assert "immutable" in r.headers["cache-control"]


def test_arquivo_sem_versao_e_revalidado(client):
    assert client.get("/static/css/site.css").headers["cache-control"] == "no-cache"
