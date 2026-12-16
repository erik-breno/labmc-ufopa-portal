import httpx
import pytest

import main

WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"0" * 50


def enviar(client, headers, conteudo=WEBP, nome="../../main.py"):
    return client.post("/api/admin/fotos", headers=headers, files={"file": (nome, conteudo)})


def test_foto_e_guardada_com_nome_do_conteudo(client, admin):
    r = enviar(client, admin)
    assert r.status_code == 200
    arquivo = r.json()["arquivo"]
    assert arquivo.startswith("/static/assets/fotos/") and arquivo.endswith(".webp")
    assert [f.read_bytes() for f in main.FOTOS_DIR.iterdir()] == [WEBP]
    assert enviar(client, admin, nome="outra.webp").json()["arquivo"] == arquivo
    assert enviar(client, admin, b"\xff\xd8\xff\xe0jpeg").json()["arquivo"].endswith(".jpg")


def test_foto_exige_senha_formato_e_tamanho(client, admin):
    assert enviar(client, {}).status_code == 401
    assert client.delete(f"/api/admin/fotos/{'a' * 20}.webp").status_code == 401
    for conteudo in (b"", b"<svg onload=alert(1)>", b"GIF89a"):
        assert enviar(client, admin, conteudo, "foto.webp").status_code == 400
    assert enviar(client, admin, WEBP + b"0" * main.FOTO_MAX_BYTES).status_code == 413
    assert not main.FOTOS_DIR.exists()


def test_foto_em_uso_nao_e_apagada(client, admin):
    arquivo = enviar(client, admin).json()["arquivo"]
    rota = "/api/admin/fotos/" + arquivo.split("/")[-1]
    conteudo = client.get("/api/content").json()
    conteudo["fotos_laboratorio"] = [{"arquivo": arquivo, "legenda": "Bancada"}]
    client.put("/api/admin/content", json=conteudo, headers=admin)
    assert client.delete(rota, headers=admin).status_code == 409

    conteudo["fotos_laboratorio"] = []
    client.put("/api/admin/content", json=conteudo, headers=admin)
    assert client.delete(rota, headers=admin).status_code == 200
    assert not list(main.FOTOS_DIR.iterdir())
    assert client.delete("/api/admin/fotos/main.py", headers=admin).status_code == 404


@pytest.mark.parametrize("erro", [None, httpx.ConnectError("fora do ar")])
def test_falha_no_github_nao_finge_que_salvou(client, admin, monkeypatch, erro):
    async def falha(**_):
        if erro:
            raise erro
        return False

    monkeypatch.setattr(main, "GITHUB_TOKEN", "x")
    monkeypatch.setattr(main, "github_upsert_file", falha)
    monkeypatch.setattr(main, "github_delete_file", falha)
    assert enviar(client, admin).status_code == 502
    assert not main.FOTOS_DIR.exists()
    assert client.delete(f"/api/admin/fotos/{'a' * 20}.webp", headers=admin).status_code == 502


def test_webp_e_servido_como_imagem(client):
    assert client.get("/static/assets/logo.webp").headers["content-type"] == "image/webp"
