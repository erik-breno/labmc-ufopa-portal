import html

import main
import projetos


def test_enderecos_sao_unicos_e_nao_mudam_com_o_titulo():
    prontos = projetos.completar([
        {"title": "Ondas no Tapajós"}, {"title": "Outro título", "slug": "ondas-no-tapajos"},
        {"title": "Ondas no Tapajós"}, {"title": "X", "slug": "../admin"}, {"title": "", "slug": None},
    ])
    assert [p["slug"] for p in prontos] == [
        "ondas-no-tapajos-2", "ondas-no-tapajos", "ondas-no-tapajos-3", "x", "projeto",
    ]
    assert projetos.completar(prontos) == prontos
    assert len(projetos.completar([{"title": "palavra " * 40}])[0]["slug"]) <= 60


def test_cena_escolhida_ou_automatica():
    casos = [
        ({"category": "ml"}, "dados"), ({"category": "cuda"}, "gpu"), ({"category": "cfd"}, "rio"),
        ({"category": "cfd", "tag": "ENSINO"}, "viga"), ({"category": "ml", "cena": "rio"}, "rio"), ({"cena": "../x"}, "rio"),
    ]
    assert [p["cena"] for p in projetos.completar([c for c, _ in casos])] == [esperada for _, esperada in casos]


def test_pagina_do_projeto_traz_titulo_resumo_e_endereco(client):
    mapa = client.get("/sitemap.xml").text
    for p in client.get("/api/content").json()["projetos"]:
        r = client.get(f"/projetos/{p['slug']}")
        assert r.status_code == 200 and "{{" not in r.text
        assert html.escape(p["title"]) in r.text and html.escape(p["summary"]) in r.text
        assert f'<link rel="canonical" href="{main.SITE_URL}/projetos/{p["slug"]}" />' in r.text
        assert f"/projetos/{p['slug']}</loc>" in mapa
    r = client.get("/projetos/nao-existe")
    assert r.status_code == 404 and 'content="noindex"' in r.text
    assert client.get("/projetos", follow_redirects=False).headers["location"] == "/#projetos"


def test_projeto_salvo_no_painel_ganha_pagina_com_texto_escapado(client, admin):
    conteudo = client.get("/api/content").json()
    conteudo["projetos"].insert(0, {
        "title": "Maré <script>alert(1)</script> {{resumo}}", "category": "cfd", "tag": "X",
        "summary": '"aspas" ' * 60, "tools": [], "problema": "Assoreamento do igarapé",
    })
    assert client.put("/api/admin/content", json=conteudo, headers=admin).status_code == 200
    conteudo = client.get("/api/content").json()
    slug = conteudo["projetos"][0]["slug"]
    r = client.get(f"/projetos/{slug}")
    assert r.status_code == 200
    assert "<script>alert(1)" not in r.text and "{{resumo}}" in r.text
    assert any("igarapé" in c["text"] for c in main.load_knowledge_chunks())

    conteudo["projetos"][0]["title"] = "Nome novo"
    client.put("/api/admin/content", json=conteudo, headers=admin)
    assert "Nome novo" in client.get(f"/projetos/{slug}").text
