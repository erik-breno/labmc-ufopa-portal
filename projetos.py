"""Endereço e cena de cada projeto.

O endereço é gravado junto com o projeto no primeiro salvamento, para não mudar quando o título for editado.
"""

import re
import unicodedata

CENAS = ("rio", "gpu", "viga", "dados")


def _endereco(titulo: str) -> str:
    simples = unicodedata.normalize("NFD", titulo).encode("ascii", "ignore").decode().lower()
    palavras = re.sub(r"[^a-z0-9]+", "-", simples).strip("-")
    if len(palavras) > 60:
        palavras = palavras[:61].rpartition("-")[0] or palavras[:60]
    return palavras or "projeto"


def _cena(projeto: dict) -> str:
    """Cena escolhida no painel ou, sem escolha, a da linha de atuação."""
    if projeto.get("cena") in CENAS:
        return projeto["cena"]
    if "ensino" in str(projeto.get("tag") or "").lower():
        return "viga"
    return {"cuda": "gpu", "ml": "dados"}.get(projeto.get("category"), "rio")


def completar(projetos: list) -> list:
    """Garante endereço único e cena válida. Quem já tem endereço mantém o seu."""
    valido = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
    usados, manter = set(), set()
    for i, p in enumerate(projetos):
        slug = p.get("slug") if isinstance(p, dict) else None
        if isinstance(slug, str) and valido.fullmatch(slug) and slug not in usados:
            usados.add(slug)
            manter.add(i)
    prontos = []
    for i, p in enumerate(projetos):
        if not isinstance(p, dict):
            prontos.append(p)
            continue
        slug = p.get("slug")
        if i not in manter:
            base = slug = _endereco(str(p.get("title") or ""))
            n = 2
            while slug in usados:
                slug, n = f"{base}-{n}", n + 1
            usados.add(slug)
        prontos.append({**p, "slug": slug, "cena": _cena(p)})
    return prontos
