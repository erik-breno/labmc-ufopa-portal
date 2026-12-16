import base64
import hashlib
import hmac
import html
import json
import logging
import mimetypes
import os
import re
import secrets
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Annotated, Any, Dict, List, Literal, Optional
from urllib.parse import quote

import httpx
from dotenv import load_dotenv
from fastapi import Body, Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints, model_validator
from pypdf import PdfReader
from sqlalchemy.exc import SQLAlchemyError

load_dotenv()

import limites  # noqa: E402  (lê variáveis do .env)
import projetos  # noqa: E402
import reservas  # noqa: E402
import storage  # noqa: E402

logger = logging.getLogger("labmc")
# Alguns sistemas não conhecem o tipo WebP e o serviriam como texto.
mimetypes.add_type("image/webp", ".webp")

app = FastAPI(
    title="Portal Institucional LabMC - UFOPA",
    description="Backend, CMS Completo em JSON, Agendamento de Máquinas/Espaço e RAG do LabMC UFOPA",
    version="2.1.0",
)


@app.middleware("http")
async def cabecalhos_de_seguranca(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.lower().startswith(("/api", "/admin", "/docs", "/redoc", "/openapi")):
        response.headers["X-Robots-Tag"] = "noindex"
    return response


@app.exception_handler(SQLAlchemyError)
async def banco_indisponivel(request: Request, exc: SQLAlchemyError):
    # Só o tipo do erro: a mensagem do SQLAlchemy inclui os dados pessoais enviados.
    logger.error("Falha no banco de dados: %s", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": MSG_INDISPONIVEL})


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DOCS_DIR = STATIC_DIR / "docs"
FOTOS_DIR = STATIC_DIR / "assets" / "fotos"
FOTO_MAX_BYTES = 3 * 1024 * 1024
DATA_FILE = BASE_DIR / "data" / "portal_content.json"

DOCS_DIR.mkdir(parents=True, exist_ok=True)
DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

FUSO_SANTAREM = timezone(timedelta(hours=-3))
MSG_INDISPONIVEL = "Serviço temporariamente indisponível. Escreva para labmc@ufopa.edu.br."
# Dados pessoais e campos calculados: nunca entram no JSON público.
CHAVES_RESERVADAS = {"agendamentos", "agendamentos_aprovados"}

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()

# Endereço usado nos metadados da página. Troque ao adotar um domínio próprio.
SITE_PADRAO = "https://labmc-ufopa-portal.onrender.com"
SITE_URL = (os.getenv("SITE_URL", "").strip() or SITE_PADRAO).rstrip("/")
GOOGLE_SITE_VERIFICATION = os.getenv("GOOGLE_SITE_VERIFICATION", "").strip()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.getenv("GITHUB_REPO", "erik-breno/labmc-ufopa-portal").strip()
GITHUB_BRANCH = os.getenv("GITHUB_BRANCH", "main").strip()

BASE_SYSTEM_INSTRUCTION = """
Você é o Assistente Institucional e Técnico do Laboratório de Modelagem Computacional (LabMC) da Universidade Federal do Oeste do Pará (UFOPA).

DIRETRIZES DE COMPORTAMENTO E ESTILO:
- Responda sempre em português do Brasil, com tom acadêmico, técnico, claro e objetivo.
- Nunca utilize travessões longos (— ou –) no texto; prefira vírgulas, parênteses ou dois-pontos.
- Utilize prioritariamente os trechos extraídos dos documentos oficiais e do catálogo do portal fornecidos no contexto abaixo.
- Se uma informação específica de edital (como data limite ou número de vagas) não constar nos documentos carregados, informe claramente que o detalhe não está nos documentos disponíveis e oriente o discente a consultar a secretaria/coordenação no Bloco 26.
- Quando a pergunta tratar de conceitos técnicos (Dinâmica dos Fluidos Computacional / CFD, equações de Navier-Stokes, OpenFOAM, programação paralela em GPU com NVIDIA CUDA, Python científico, NumPy, SciPy ou métodos numéricos), forneça explicações didáticas e exemplos de código claros.

DADOS INSTITUCIONAIS FIXOS DO LABMC (UFOPA):
- Nome completo: Laboratório de Modelagem Computacional (LabMC).
- Vinculação institucional: Programa de Ciência e Tecnologia (PC&T) e Instituto de Engenharia e Geociências (IEG) da Universidade Federal do Oeste do Pará (UFOPA).
- Localização física: Bloco 26, Unidade Tapajós, Santarém, Pará. Área física dedicada: 36 metros quadrados.
- Coordenação: Prof. Dr. Josecley Fialho Góes.
- Funcionamento regular: Segunda a sexta-feira, das 08h00 às 21h00. Os horários da agenda semanal fixa não aceitam reservas; a disponibilidade está no calendário da aba Solicitar Máquina / Espaço.
- Canais oficiais: E-mail labmc@ufopa.edu.br e Instagram @labmc.ufopa.
"""


def Texto(maximo: int, minimo: int = 1):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimo, max_length=maximo)]


Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=254, pattern=r"^[^@\s<>\"']+@[^@\s<>\"']+\.[^@\s<>\"']+$"),
]


class HistoryItem(BaseModel):
    role: str
    text: str = Field(max_length=8000)


class ChatRequest(BaseModel):
    message: str = Field(max_length=2000)
    history: Optional[List[HistoryItem]] = Field(default=[], max_length=50)


class ChatResponse(BaseModel):
    reply: str
    mode: str
    sources_used: List[str] = []


class BookingCreateRequest(BaseModel):
    tipo_solicitacao: Literal["maquina", "espaco"]
    solicitante_nome: Texto(200)
    matricula_siape: Texto(60)
    email: Email
    vinculo_curso: Texto(200)
    recurso_ou_finalidade: Texto(300)
    data_desejada: date
    horario_inicio: time
    horario_fim: time
    justificativa: Texto(2000)

    @model_validator(mode="after")
    def validar_periodo(self):
        if self.data_desejada < datetime.now(FUSO_SANTAREM).date():
            raise ValueError("A data desejada já passou.")
        if self.horario_fim <= self.horario_inicio:
            raise ValueError("O término deve ser depois do início.")
        return self


class BookingDecisionRequest(BaseModel):
    status: Literal["APROVADO", "RECUSADO", "PENDENTE"]
    observacao_admin: str = Field(default="", max_length=2000)


class ContactRequest(BaseModel):
    nome: Texto(200)
    email: Email
    assunto: Texto(200)
    mensagem: Texto(5000)


def verify_admin(request: Request, x_admin_token: Optional[str] = Header(None)):
    if not ADMIN_PASSWORD:
        raise HTTPException(
            status_code=503,
            detail="Painel administrativo desativado: defina a variável de ambiente ADMIN_PASSWORD no servidor.",
        )
    ip = limites.ip_cliente(request)
    if limites.falhas_login.excedido(ip):
        raise HTTPException(status_code=429, detail="Muitas tentativas de acesso. Aguarde 15 minutos.")
    if not hmac.compare_digest((x_admin_token or "").strip().encode(), ADMIN_PASSWORD.encode()):
        if x_admin_token:
            limites.falhas_login.registrar(ip)
        raise HTTPException(status_code=401, detail="Senha administrativa inválida ou não informada.")


def exigir_banco_persistente():
    """Evita confirmar um pedido que seria perdido no próximo reinício do servidor."""
    if not storage.persistente():
        logger.error("DATABASE_URL não configurada: agendamentos e contato estão desativados.")
        raise HTTPException(status_code=503, detail=MSG_INDISPONIVEL)


def agora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def documento_disponivel(doc: dict) -> bool:
    caminho = str(doc.get("arquivo_pdf", ""))
    if caminho.startswith("https://"):
        return True
    return caminho.startswith("/static/docs/") and (DOCS_DIR / Path(caminho).name).is_file()


def limpar_conteudo(dados: Dict[str, Any]) -> Dict[str, Any]:
    limpo = {k: v for k, v in dados.items() if k not in CHAVES_RESERVADAS}
    if isinstance(limpo.get("documentos"), list):
        limpo["documentos"] = [
            {k: v for k, v in d.items() if k != "disponivel"} if isinstance(d, dict) else d for d in limpo["documentos"]
        ]
    if isinstance(limpo.get("projetos"), list):
        limpo["projetos"] = projetos.completar(limpo["projetos"])
    return limpo


async def github_upsert_file(repo_path: str, content_bytes: bytes, commit_message: str) -> bool:
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return False

    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        sha = None
        get_res = await client.get(api_url, headers=headers, params={"ref": GITHUB_BRANCH})
        if get_res.status_code == 200:
            sha = get_res.json().get("sha")

        payload = {
            "message": commit_message,
            "content": base64.b64encode(content_bytes).decode("utf-8"),
            "branch": GITHUB_BRANCH,
        }
        if sha:
            payload["sha"] = sha

        put_res = await client.put(api_url, headers=headers, json=payload)
        return put_res.status_code in {200, 201}


async def github_delete_file(repo_path: str, commit_message: str) -> bool:
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return False

    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        get_res = await client.get(api_url, headers=headers, params={"ref": GITHUB_BRANCH})
        if get_res.status_code != 200:
            return False

        sha = get_res.json().get("sha")
        if not sha:
            return False

        del_res = await client.request(
            "DELETE",
            api_url,
            headers=headers,
            json={
                "message": commit_message,
                "sha": sha,
                "branch": GITHUB_BRANCH,
            },
        )
        return del_res.status_code == 200


def extract_text_from_file(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    try:
        if suffix == ".pdf":
            reader = PdfReader(str(file_path))
            pages_text = [page.extract_text().strip() for page in reader.pages if (page.extract_text() or "").strip()]
            return "\n".join(pages_text)
        elif suffix in {".md", ".txt"}:
            return file_path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        return ""
    return ""


def load_knowledge_chunks() -> List[dict]:
    chunks = []
    if DOCS_DIR.exists():
        for file_path in sorted(DOCS_DIR.iterdir()):
            if file_path.is_file() and file_path.suffix.lower() in {".pdf", ".md", ".txt"}:
                raw_text = extract_text_from_file(file_path)
                if not raw_text:
                    continue
                for i in range(0, len(raw_text), 1000):
                    snippet = raw_text[i : i + 1200].strip()
                    if snippet:
                        chunks.append({"source": file_path.name, "text": snippet})

    if DATA_FILE.exists():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8-sig"))
            for ev in data.get("eventos", []):
                chunks.append({
                    "source": "Catálogo de Eventos e Editais",
                    "text": f"Evento/Edital ({ev.get('badge', '')} - {ev.get('local', '')}): {ev.get('titulo', '')}. {ev.get('descricao', '')} {ev.get('detalhes', '')}"
                })
            for proj in data.get("projetos", []):
                chunks.append({
                    "source": "Projetos de Pesquisa",
                    "text": f"Projeto ({proj.get('tag', '')}): {proj.get('title', '')}. {proj.get('summary', '')} Ferramentas: {', '.join(proj.get('tools', []))}."
                            f" {proj.get('problema') or ''} {proj.get('metodo') or ''} {' '.join(proj.get('resultados') or [])}"
                })
            peex = data.get("peex") or {}
            if peex.get("visivel"):
                equipe = "; ".join(f"{p.get('nome', '')} ({p.get('papel', '')})" for p in peex.get("equipe", []))
                chunks.append({
                    "source": "Projeto PEEx",
                    "text": f"Projeto PEEx do LabMC: {peex.get('titulo', '')}. {peex.get('resumo', '')} Edital: {peex.get('edital', '')}. Situação: {peex.get('situacao', '')}. Onde atua: {peex.get('publico', '')}. Bolsas: {peex.get('bolsas', '')}. Equipe: {equipe}."
                })
                for at in peex.get("atividades", []):
                    chunks.append({
                        "source": "Projeto PEEx",
                        "text": f"Atividade do projeto PEEx ({at.get('quando') or at.get('inicio', '')}): {at.get('titulo', '')}. {at.get('descricao', '')}"
                    })
            for doc in data.get("documentos", []):
                chunks.append({
                    "source": "Normas e Manuais",
                    "text": f"Documento ({doc.get('titulo', '')}): {doc.get('descricao', '')} {doc.get('resumo', '')}"
                })
            for pub in data.get("producoes", []):
                chunks.append({
                    "source": "Produção Científica",
                    "text": f"Publicação ({pub.get('year', '')} - {pub.get('type', '')}): {pub.get('title', '')}. Autores: {pub.get('authors', '')}. Veículo: {pub.get('venue', '')}."
                })
            for eq in data.get("infraestrutura", []):
                chunks.append({
                    "source": "Infraestrutura e Equipamentos",
                    "text": f"Recurso ({eq.get('recurso', '')}): {eq.get('especificacao', '')}. Aplicação: {eq.get('aplicacao', '')}. Status: {eq.get('status', '')}."
                })
            for mem in data.get("equipe", []):
                chunks.append({
                    "source": "Equipe do LabMC",
                    "text": f"Membro ({mem.get('role', '')}): {mem.get('name', '')}. Área: {mem.get('area', '')}."
                })
        except Exception:
            pass

    return chunks


def retrieve_relevant_context(query: str, top_k: int = 4) -> tuple[str, List[str]]:
    chunks = load_knowledge_chunks()
    if not chunks:
        return "", []

    tokens = set(re.findall(r"\w{3,}", query.lower()))
    if not tokens:
        selected = chunks[:top_k]
    else:
        scored = []
        for chunk in chunks:
            text_lower = chunk["text"].lower()
            score = sum(1 for tok in tokens if tok in text_lower)
            scored.append((score, chunk))
        scored.sort(key=lambda item: item[0], reverse=True)
        selected = [item[1] for item in scored[:top_k] if item[0] > 0]
        if not selected:
            selected = chunks[:2]

    context_blocks = []
    sources_used = []
    for item in selected:
        src = item["source"]
        if src not in sources_used:
            sources_used.append(src)
        context_blocks.append(f"[Fonte: {src}]\n{item['text']}")

    return "\n\n---\n\n".join(context_blocks), sources_used


@app.get("/api/health")
async def health_check():
    docs = [f.name for f in DOCS_DIR.iterdir() if f.is_file() and f.suffix.lower() in {".pdf", ".md", ".txt"}] if DOCS_DIR.exists() else []
    return {
        "status": "ok",
        "service": "labmc-ufopa-portal",
        "ai_configured": bool(GEMINI_API_KEY),
        "github_sync": bool(GITHUB_TOKEN),
        "indexed_docs": len(docs),
        "docs_list": docs,
    }


def regras_reserva() -> reservas.Regras:
    return reservas.carregar_regras(json.loads(DATA_FILE.read_text(encoding="utf-8-sig")))


def agenda_aprovada() -> List[dict]:
    """Agenda pública: sem nome, contato ou protocolo de quem solicitou."""
    campos = ("tipo_solicitacao", "recurso_ou_finalidade", "data_desejada", "horario_inicio", "horario_fim")
    hoje = datetime.now(FUSO_SANTAREM).date().isoformat()
    try:
        aprovados = [b for b in storage.listar_agendamentos("APROVADO") if b["data_desejada"] >= hoje]
    except SQLAlchemyError as exc:
        logger.error("Agenda aprovada indisponível: %s", type(exc).__name__)
        return []
    aprovados.sort(key=lambda b: (b["data_desejada"], b["horario_inicio"]))
    return [{c: b[c] for c in campos} for b in aprovados]


@app.get("/api/content")
def get_portal_content():
    if not DATA_FILE.exists():
        raise HTTPException(status_code=404, detail="Arquivo portal_content.json não encontrado.")
    try:
        data = limpar_conteudo(json.loads(DATA_FILE.read_text(encoding="utf-8-sig")))
        for doc in data.get("documentos", []):
            doc["disponivel"] = documento_disponivel(doc)
        data.setdefault("reservas", reservas.PADRAO)
        data["agendamentos_aprovados"] = agenda_aprovada()
        return data
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Erro ao ler dados estruturados do portal.") from exc


@app.post("/api/bookings", dependencies=[Depends(exigir_banco_persistente)])
def create_booking_request(payload: BookingCreateRequest, request: Request):
    """Recebe uma solicitação pública de Máquina (PC) ou Espaço Físico (Evento/Reunião/Aula) com status PENDENTE."""
    limites.agendamentos.consumir(limites.ip_cliente(request))
    protocolo = f"LABMC-{secrets.token_hex(5).upper()}"
    registro = {
        **payload.model_dump(),
        "data_desejada": payload.data_desejada.isoformat(),
        "horario_inicio": payload.horario_inicio.strftime("%H:%M"),
        "horario_fim": payload.horario_fim.strftime("%H:%M"),
        "protocolo": protocolo,
        "status": "PENDENTE",
        "observacao_admin": "",
        "criado_em": agora(),
    }
    motivo = reservas.motivo_indisponivel(regras_reserva(), registro, storage.listar_agendamentos("APROVADO"))
    if motivo:
        raise HTTPException(status_code=409, detail=motivo)
    storage.criar_agendamento(registro)
    return {"status": "ok", "protocolo": protocolo, "situacao": "PENDENTE"}


@app.get("/api/availability")
def get_availability(data: Optional[date] = None):
    """Disponibilidade da semana (segunda a sexta) que contém a data informada."""
    agora_local = datetime.now(FUSO_SANTAREM)
    hoje = agora_local.date()
    # No fim de semana, a semana útil que interessa é a próxima.
    data = data or (hoje + timedelta(days=7 - hoje.weekday()) if hoje.weekday() > 4 else hoje)
    if not hoje - timedelta(days=7) <= data <= hoje + timedelta(days=400):
        raise HTTPException(status_code=400, detail="Data fora do período disponível para consulta.")
    return reservas.semana(regras_reserva(), data, storage.listar_agendamentos("APROVADO"), agora_local)


@app.get("/api/occupancy")
def get_occupancy():
    """Situação do laboratório agora e nos próximos dias úteis, sem dados de quem reservou."""
    return reservas.ocupacao(regras_reserva(), storage.listar_agendamentos("APROVADO"), datetime.now(FUSO_SANTAREM))


@app.get("/api/bookings/status/{protocolo}")
def check_booking_status(protocolo: str, request: Request):
    """Consulta somente por protocolo: a matrícula não é segredo e exporia pedidos de terceiros."""
    limites.consultas.consumir(limites.ip_cliente(request))
    b = storage.buscar_agendamento(protocolo.strip().upper())
    if not b:
        return {"results": []}
    campos = (
        "protocolo", "tipo_solicitacao", "recurso_ou_finalidade", "data_desejada",
        "horario_inicio", "horario_fim", "status", "observacao_admin",
    )
    return {"results": [{c: b[c] for c in campos}]}


@app.post("/api/contact", dependencies=[Depends(exigir_banco_persistente)])
def create_contact_message(payload: ContactRequest, request: Request):
    limites.contato.consumir(limites.ip_cliente(request))
    storage.criar_mensagem({**payload.model_dump(), "id": secrets.token_hex(8), "criado_em": agora()})
    return {"status": "ok"}


@app.post("/api/admin/login", dependencies=[Depends(verify_admin)])
async def admin_login():
    return {
        "authenticated": True,
        "github_sync": bool(GITHUB_TOKEN),
        "banco_persistente": storage.persistente(),
    }


@app.get("/api/admin/bookings", dependencies=[Depends(verify_admin)])
def admin_list_bookings():
    """Lista os pedidos; em `conflito`, por que um pedido futuro não cabe (ou não cabe mais) na agenda."""
    regras = regras_reserva()
    pedidos = storage.listar_agendamentos()
    aprovados = [p for p in pedidos if p["status"] == "APROVADO"]
    hoje = datetime.now(FUSO_SANTAREM).date().isoformat()
    for p in pedidos:
        verificar = p["status"] != "RECUSADO" and p["data_desejada"] >= hoje
        p["conflito"] = reservas.motivo_indisponivel(regras, p, aprovados) if verificar else None
    return {"results": pedidos}


@app.get("/api/admin/messages", dependencies=[Depends(verify_admin)])
def admin_list_messages():
    return {"results": storage.listar_mensagens()}


@app.delete("/api/admin/messages/{id_mensagem}", dependencies=[Depends(verify_admin)])
def admin_delete_message(id_mensagem: str):
    if not storage.excluir_mensagem(id_mensagem):
        raise HTTPException(status_code=404, detail="Mensagem não encontrada.")
    return {"status": "deleted"}


@app.put("/api/admin/content", dependencies=[Depends(verify_admin)])
async def admin_update_full_content(
    payload: Dict[str, Any] = Body(...),
    commit_msg: str = Header("chore(admin): atualiza conteudo do portal LabMC", alias="X-Commit-Message"),
):
    try:
        reservas.carregar_regras(payload)
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        detalhe = str(exc) if isinstance(exc, ValueError) else "Agenda ou regras de reserva em formato inválido."
        raise HTTPException(status_code=422, detail=detalhe) from exc
    try:
        updated_json = json.dumps(limpar_conteudo(payload), ensure_ascii=False, indent=2)
        DATA_FILE.write_text(updated_json, encoding="utf-8")
        synced = await github_upsert_file(
            repo_path="data/portal_content.json",
            content_bytes=updated_json.encode("utf-8"),
            commit_message=commit_msg,
        )
        return {"status": "ok", "github_synced": synced}
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Erro ao salvar conteúdo estruturado do portal.") from exc


@app.put("/api/admin/bookings/{protocolo}", dependencies=[Depends(verify_admin)])
def admin_decide_booking(protocolo: str, decision: BookingDecisionRequest):
    """Aprova, recusa ou reabre uma solicitação de Máquina (PC) ou Espaço Físico."""
    observacao = decision.observacao_admin.strip()
    if decision.status == "APROVADO":
        regras = regras_reserva()
        try:
            motivo = storage.aprovar_agendamento(
                protocolo, observacao, lambda pedido, aprovados: reservas.motivo_indisponivel(regras, pedido, aprovados)
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Solicitação não encontrada.") from None
        if motivo:
            raise HTTPException(status_code=409, detail=f"Não foi possível aprovar. {motivo}")
    elif not storage.decidir_agendamento(protocolo, decision.status, observacao):
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    return {"status": "ok"}


@app.delete("/api/admin/bookings/{protocolo}", dependencies=[Depends(verify_admin)])
def admin_delete_booking(protocolo: str):
    if not storage.excluir_agendamento(protocolo):
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    return {"status": "deleted"}


@app.post("/api/admin/upload-doc", dependencies=[Depends(verify_admin)])
async def admin_upload_doc(
    file: UploadFile = File(...),
    titulo: str = Form(""),
    tag: str = Form("DOCUMENTO OFICIAL"),
    descricao: str = Form(""),
    add_to_portal: bool = Form(True),
):

    filename = Path(file.filename or "documento.pdf").name
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", filename)
    if Path(safe_name).suffix.lower() not in {".pdf", ".md", ".txt"}:
        raise HTTPException(status_code=400, detail="Formato não suportado. Envie arquivos .pdf, .md ou .txt.")

    dest_path = DOCS_DIR / safe_name
    content_bytes = await file.read()
    dest_path.write_bytes(content_bytes)

    synced_doc = await github_upsert_file(
        repo_path=f"static/docs/{safe_name}",
        content_bytes=content_bytes,
        commit_message=f"docs(admin): adiciona documento {safe_name}",
    )

    if add_to_portal and DATA_FILE.exists():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8-sig"))
            docs_list = data.setdefault("documentos", [])
            caminho = f"/static/docs/{safe_name}"
            existente = next((d for d in docs_list if d.get("arquivo_pdf") == caminho), None)
            if existente:
                # O documento já está no catálogo: só troca o que foi preenchido no formulário.
                if titulo.strip():
                    existente["titulo"] = titulo.strip()
                if descricao.strip():
                    existente["descricao"] = existente["resumo"] = descricao.strip()
            else:
                doc_desc = descricao.strip() or f"Documento oficial disponibilizado pela coordenação do LabMC ({safe_name})."
                docs_list.insert(0, {
                    "tag": tag.strip().upper() or "DOCUMENTO",
                    "titulo": titulo.strip() or safe_name,
                    "descricao": doc_desc,
                    "resumo": doc_desc,
                    "arquivo_pdf": caminho,
                })
            updated_json = json.dumps(limpar_conteudo(data), ensure_ascii=False, indent=2)
            DATA_FILE.write_text(updated_json, encoding="utf-8")
            await github_upsert_file(
                repo_path="data/portal_content.json",
                content_bytes=updated_json.encode("utf-8"),
                commit_message=f"chore(admin): registra {safe_name} no catalogo do portal",
            )
        except Exception:
            pass

    return {"status": "ok", "filename": safe_name, "github_synced": synced_doc}


@app.delete("/api/admin/docs/{filename}", dependencies=[Depends(verify_admin)])
async def admin_delete_doc(filename: str):
    safe_name = Path(filename).name
    target = DOCS_DIR / safe_name
    if target.exists():
        target.unlink()

    synced_del = await github_delete_file(
        repo_path=f"static/docs/{safe_name}",
        commit_message=f"docs(admin): remove documento {safe_name}",
    )

    if DATA_FILE.exists():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8-sig"))
            docs_list = data.get("documentos", [])
            new_docs = [d for d in docs_list if not str(d.get("arquivo_pdf", "")).endswith(f"/{safe_name}")]
            if len(new_docs) != len(docs_list):
                data["documentos"] = new_docs
                updated_json = json.dumps(limpar_conteudo(data), ensure_ascii=False, indent=2)
                DATA_FILE.write_text(updated_json, encoding="utf-8")
                await github_upsert_file(
                    repo_path="data/portal_content.json",
                    content_bytes=updated_json.encode("utf-8"),
                    commit_message=f"chore(admin): remove referencia de {safe_name} do catalogo",
                )
        except Exception:
            pass

    return {"status": "deleted", "filename": safe_name, "github_synced": synced_del}


def tipo_da_foto(conteudo: bytes) -> Optional[str]:
    """Extensão conforme o conteúdo do arquivo, e não o nome enviado."""
    if conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "webp"
    if conteudo[:3] == b"\xff\xd8\xff":
        return "jpg"
    return None


@app.post("/api/admin/fotos", dependencies=[Depends(verify_admin)])
async def admin_upload_foto(file: UploadFile = File(...)):
    """Guarda uma foto já reduzida pelo painel e devolve o endereço dela."""
    conteudo = await file.read(FOTO_MAX_BYTES + 1)
    if len(conteudo) > FOTO_MAX_BYTES:
        raise HTTPException(status_code=413, detail="Foto grande demais. O limite é 3 MB.")
    extensao = tipo_da_foto(conteudo)
    if not extensao:
        raise HTTPException(status_code=400, detail="Formato não suportado. Envie uma foto em JPG ou WebP.")

    # O nome vem do conteúdo: a mesma foto nunca é gravada duas vezes nem substitui outra.
    nome = f"{hashlib.sha256(conteudo).hexdigest()[:20]}.{extensao}"
    try:
        # A publicação fica por conta do salvamento do conteúdo, logo em seguida.
        sincronizada = await github_upsert_file(
            repo_path=f"static/assets/fotos/{nome}",
            content_bytes=conteudo,
            commit_message=f"chore(admin): adiciona foto {nome} [skip render]",
        )
    except httpx.HTTPError:
        sincronizada = False
    if GITHUB_TOKEN and not sincronizada:
        # Só no disco, a foto sumiria no próximo reinício do servidor.
        raise HTTPException(status_code=502, detail="Não foi possível guardar a foto no GitHub. Tente novamente.")

    FOTOS_DIR.mkdir(parents=True, exist_ok=True)
    (FOTOS_DIR / nome).write_bytes(conteudo)
    return {"status": "ok", "arquivo": f"/static/assets/fotos/{nome}", "github_synced": sincronizada}


@app.delete("/api/admin/fotos/{nome}", dependencies=[Depends(verify_admin)])
async def admin_delete_foto(nome: str):
    if not re.fullmatch(r"[0-9a-f]{20}\.(?:webp|jpg)", nome):
        raise HTTPException(status_code=404, detail="Foto não encontrada.")
    if DATA_FILE.exists() and nome in DATA_FILE.read_text(encoding="utf-8-sig"):
        raise HTTPException(status_code=409, detail="Esta foto ainda aparece no site.")
    (FOTOS_DIR / nome).unlink(missing_ok=True)
    try:
        sincronizada = await github_delete_file(
            repo_path=f"static/assets/fotos/{nome}", commit_message=f"chore(admin): remove foto {nome}"
        )
    except httpx.HTTPError:
        sincronizada = False
    if GITHUB_TOKEN and not sincronizada:
        raise HTTPException(status_code=502, detail="Não foi possível apagar a foto no GitHub.")
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(payload: ChatRequest, request: Request):
    user_message = payload.message.strip()
    if not user_message:
        raise HTTPException(status_code=400, detail="A mensagem não pode estar vazia.")

    if not GEMINI_API_KEY:
        raise HTTPException(status_code=503, detail="GEMINI_API_KEY não configurada no ambiente do servidor.")

    limites.chat_por_ip.consumir(limites.ip_cliente(request))
    limites.chat_total.consumir("total")

    retrieved_context, sources_used = retrieve_relevant_context(user_message)

    full_system_instruction = BASE_SYSTEM_INSTRUCTION
    if retrieved_context:
        full_system_instruction += (
            "\n\nCONTEXTO EXTRAÍDO DOS DOCUMENTOS E REGISTROS DO LABMC:\n"
            f"{retrieved_context}"
        )

    contents = []
    for item in (payload.history or [])[-10:]:
        role = "user" if item.role == "user" else "model"
        contents.append({"role": role, "parts": [{"text": item.text}]})

    contents.append({"role": "user", "parts": [{"text": user_message}]})

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent"
    )

    request_body = {
        "systemInstruction": {"parts": [{"text": full_system_instruction}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 900,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(url, json=request_body, headers={"x-goog-api-key": GEMINI_API_KEY})
            response.raise_for_status()
            data = response.json()

        reply_text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )

        if not reply_text:
            raise ValueError("Resposta vazia retornada pelo modelo.")

        reply_text = reply_text.replace(" — ", ", ").replace("—", ", ").replace(" – ", ", ")

        return ChatResponse(reply=reply_text, mode="api", sources_used=sources_used)

    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Erro na comunicação com a API externa: {exc.response.status_code}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Falha interna ao processar a resposta do assistente.") from exc


class ArquivosEstaticos(StaticFiles):
    """Arquivos pedidos com ?v=<hash> nunca mudam; os demais são revalidados a cada visita."""

    async def get_response(self, path: str, scope):
        resposta = await super().get_response(path, scope)
        if resposta.status_code in {200, 304}:
            versionado = scope.get("query_string", b"").startswith(b"v=")
            resposta.headers["Cache-Control"] = (
                "public, max-age=31536000, immutable" if versionado else "no-cache"
            )
        return resposta


def dados_estruturados() -> str:
    """Descrição do laboratório no formato schema.org, lida pelos buscadores."""
    conteudo = json.loads(DATA_FILE.read_text(encoding="utf-8-sig"))
    inst = conteudo.get("institucional") or {}
    dados = {
        "@context": "https://schema.org",
        "@type": "ResearchOrganization",
        "@id": f"{SITE_URL}/#laboratorio",
        "name": inst.get("titulo") or "Laboratório de Modelagem Computacional",
        "alternateName": ["LabMC", "LabMC UFOPA"],
        "url": f"{SITE_URL}/",
        "logo": f"{SITE_URL}/static/assets/logo.webp",
        "image": f"{SITE_URL}/static/assets/compartilhamento.jpg",
        "description": "Laboratório de ensino, pesquisa e extensão em dinâmica dos fluidos computacional, "
                       "computação paralela em GPU e ciência de dados.",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "Rua Vera Paz, s/n, Bloco 26, Unidade Tapajós, Salé",
            "addressLocality": "Santarém",
            "addressRegion": "PA",
            "postalCode": "68040-255",
            "addressCountry": "BR",
        },
        "parentOrganization": {
            "@type": "CollegeOrUniversity",
            "name": "Universidade Federal do Oeste do Pará",
            "alternateName": "UFOPA",
            "url": "https://www.ufopa.edu.br/",
        },
        "knowsAbout": ["Dinâmica dos Fluidos Computacional", "Computação paralela em GPU", "Aprendizado de máquina"],
    }
    if str(inst.get("instagram") or "").startswith("https://"):
        dados["sameAs"] = [inst["instagram"]]
    # "<" escapado para que nenhum texto do painel consiga fechar a tag <script>.
    return json.dumps(dados, ensure_ascii=False).replace("<", "\\u003c")


def metadados() -> str:
    partes = []
    if GOOGLE_SITE_VERIFICATION:
        partes.append(f'<meta name="google-site-verification" content="{html.escape(GOOGLE_SITE_VERIFICATION)}" />')
    try:
        partes.append(f'<script type="application/ld+json">{dados_estruturados()}</script>')
    except (OSError, ValueError, AttributeError) as exc:
        logger.error("Dados estruturados indisponíveis: %s", type(exc).__name__)
    return "\n  ".join(partes)


def pagina(arquivo: Path, campos: Optional[Dict[str, str]] = None, status: int = 200) -> HTMLResponse:
    """Serve o HTML com os metadados e a versão (hash) dos arquivos de CSS, script e imagem.

    `campos` preenche as marcas {{nome}} da página, sempre com o texto escapado.
    """

    def versionar(m: re.Match) -> str:
        alvo = STATIC_DIR / m.group(1)
        if not alvo.is_file():
            return m.group(0)
        return f"{m.group(0)}?v={hashlib.sha256(alvo.read_bytes()).hexdigest()[:10]}"

    texto = arquivo.read_text(encoding="utf-8").replace(SITE_PADRAO, SITE_URL)
    texto = texto.replace("<!-- dados-do-servidor -->", metadados())
    # Antes do versionamento, porque a imagem da cena é um dos campos; uma passada só, para que
    # um texto do painel nunca seja lido como outra marca.
    if campos:
        texto = re.sub(r"\{\{(\w+)\}\}", lambda m: html.escape(campos[m.group(1)]), texto)
    texto = re.sub(r"/static/((?:css|js|assets)/[\w./-]+)", versionar, texto)
    return HTMLResponse(texto, status_code=status, headers={"Cache-Control": "no-cache"})


if STATIC_DIR.exists():
    app.mount("/static", ArquivosEstaticos(directory=str(STATIC_DIR)), name="static")


@app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
async def robots():
    # /admin e /api usam X-Robots-Tag: bloqueá-los aqui impediria o Google de ler o noindex
    # e de carregar o conteúdo que a página busca na API.
    return PlainTextResponse(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")


@app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
async def sitemap():
    enderecos = [f"{SITE_URL}/", f"{SITE_URL}/simulador"]
    if peex_publicado():
        enderecos.append(f"{SITE_URL}/peex")
    enderecos += [f"{SITE_URL}/projetos/{p['slug']}" for p in listar_projetos()]
    enderecos += [f"{SITE_URL}/static/docs/{quote(f.name)}" for f in sorted(DOCS_DIR.glob("*.pdf"))]
    urls = "".join(f"<url><loc>{html.escape(u)}</loc></url>" for u in enderecos)
    return Response(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
        media_type="application/xml",
    )


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
async def serve_index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Arquivo static/index.html não encontrado.")
    return pagina(index_file)


def peex_publicado() -> bool:
    try:
        peex = json.loads(DATA_FILE.read_text(encoding="utf-8-sig")).get("peex") or {}
        return bool(peex.get("visivel") and peex.get("titulo"))
    except (OSError, ValueError, AttributeError):
        return False


@app.api_route("/peex", methods=["GET", "HEAD"], include_in_schema=False)
async def serve_peex():
    if not peex_publicado():
        return RedirectResponse("/", status_code=302)
    return pagina(STATIC_DIR / "peex.html")


@app.api_route("/simulador", methods=["GET", "HEAD"], include_in_schema=False)
async def serve_simulador():
    return pagina(STATIC_DIR / "simulador.html")


def listar_projetos() -> List[dict]:
    try:
        lista = json.loads(DATA_FILE.read_text(encoding="utf-8-sig")).get("projetos") or []
        return [p for p in projetos.completar(lista) if isinstance(p, dict) and p.get("title")]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


@app.api_route("/projetos", methods=["GET", "HEAD"], include_in_schema=False)
async def serve_projetos():
    return RedirectResponse("/#projetos", status_code=302)


@app.api_route("/projetos/{slug}", methods=["GET", "HEAD"], include_in_schema=False)
async def serve_projeto(slug: str):
    projeto = next((p for p in listar_projetos() if p["slug"] == slug), None)
    if not projeto:
        return pagina(STATIC_DIR / "projeto.html", {
            "titulo": "Projeto não encontrado", "cena": "rio", "endereco": f"{SITE_URL}/#projetos", "robots": "noindex",
            "resumo": "Este endereço não corresponde a nenhum projeto publicado. Veja abaixo os projetos do laboratório.",
            "descricao": "Projetos do LabMC, na UFOPA.",
        }, status=404)
    resumo = " ".join(str(projeto.get("summary") or "").split())
    return pagina(STATIC_DIR / "projeto.html", {
        "titulo": str(projeto["title"]), "resumo": resumo, "cena": projeto["cena"], "robots": "index, follow",
        "endereco": f"{SITE_URL}/projetos/{slug}",
        "descricao": resumo if len(resumo) <= 160 else resumo[:157].rpartition(" ")[0] + "...",
    })


@app.get("/admin")
@app.get("/admin/")
@app.get("/Admin")
@app.get("/Admin/")
async def serve_admin():
    admin_file = STATIC_DIR / "admin.html"
    if not admin_file.exists():
        raise HTTPException(status_code=404, detail="Arquivo static/admin.html não encontrado.")
    return pagina(admin_file)