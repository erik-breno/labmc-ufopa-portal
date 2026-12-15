import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import main

RAIZ = Path(__file__).resolve().parent.parent
SENHA = "senha-de-teste"


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Cliente da API usando uma cópia dos dados, sem tocar no arquivo real nem no GitHub."""
    dados = tmp_path / "portal_content.json"
    shutil.copy(RAIZ / "data" / "portal_content.json", dados)
    docs = tmp_path / "docs"
    docs.mkdir()

    monkeypatch.setattr(main, "DATA_FILE", dados)
    monkeypatch.setattr(main, "DOCS_DIR", docs)
    monkeypatch.setattr(main, "ADMIN_PASSWORD", SENHA)
    monkeypatch.setattr(main, "GITHUB_TOKEN", "")
    monkeypatch.setattr(main, "GEMINI_API_KEY", "")
    return TestClient(main.app)


@pytest.fixture
def admin():
    return {"x-admin-token": SENHA}


@pytest.fixture
def pedido():
    return {
        "tipo_solicitacao": "maquina",
        "solicitante_nome": "Maria Teste da Silva",
        "matricula_siape": "2026000123",
        "email": "maria@exemplo.com",
        "vinculo_curso": "Ciência e Tecnologia",
        "recurso_ou_finalidade": "PC 03 (GPU)",
        "data_desejada": "2027-03-10",
        "horario_inicio": "14:00",
        "horario_fim": "16:00",
        "justificativa": "Simulação de escoamento no OpenFOAM",
    }


def ler(client_dados_path):
    return json.loads(Path(client_dados_path).read_text(encoding="utf-8"))
