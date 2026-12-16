import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

import limites
import main
import storage

RAIZ = Path(__file__).resolve().parent.parent
SENHA = "senha-de-teste"


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Cliente da API usando uma cópia dos dados, sem tocar no arquivo real nem no GitHub."""
    dados = tmp_path / "portal_content.json"
    shutil.copy(RAIZ / "data" / "portal_content.json", dados)
    # Feriados reais não podem interferir nas datas usadas pelos testes.
    conteudo = json.loads(dados.read_text(encoding="utf-8"))
    conteudo["reservas"]["fechamentos"] = []
    dados.write_text(json.dumps(conteudo, ensure_ascii=False), encoding="utf-8")
    docs = tmp_path / "docs"
    docs.mkdir()

    monkeypatch.setattr(main, "DATA_FILE", dados)
    monkeypatch.setattr(main, "DOCS_DIR", docs)
    monkeypatch.setattr(main, "FOTOS_DIR", tmp_path / "fotos")
    monkeypatch.setattr(main, "ADMIN_PASSWORD", SENHA)
    monkeypatch.setattr(main, "GITHUB_TOKEN", "")
    monkeypatch.setattr(main, "GEMINI_API_KEY", "")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("RENDER", raising=False)

    banco = create_engine(f"sqlite:///{(tmp_path / 'teste.db').as_posix()}")
    storage.usar_engine(banco)
    for limitador in limites.TODOS:
        limitador.limpar()
    yield TestClient(main.app)
    storage.usar_engine(None)
    banco.dispose()


@pytest.fixture
def admin():
    return {"x-admin-token": SENHA}


GPU = "Estação GPU NVIDIA CUDA (Processamento Paralelo)"
BANCADA = "PC Bancada Linux (Python / Ciência de Dados / TCC)"


def proxima_segunda():
    """Uma segunda-feira daqui a pelo menos 30 dias."""
    dia = date.today() + timedelta(days=30)
    return dia + timedelta(days=-dia.weekday() % 7)


@pytest.fixture
def pedido():
    return {
        "tipo_solicitacao": "maquina",
        "solicitante_nome": "Maria Teste da Silva",
        "matricula_siape": "2026000123",
        "email": "maria@exemplo.com",
        "vinculo_curso": "Ciência e Tecnologia",
        "recurso_ou_finalidade": GPU,
        "data_desejada": proxima_segunda().isoformat(),
        "horario_inicio": "18:00",
        "horario_fim": "20:00",
        "justificativa": "Simulação de escoamento no OpenFOAM",
    }
