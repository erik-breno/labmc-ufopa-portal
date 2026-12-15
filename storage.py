"""Banco de dados dos agendamentos e das mensagens de contato.

Estes registros contêm dados pessoais (LGPD) e, por isso, nunca vão para o
portal_content.json, que é público e sincronizado com o GitHub.

Em produção, defina DATABASE_URL (PostgreSQL). Sem ela, usa um SQLite local.
"""

import os
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Dict, List, Optional

from sqlalchemy import Column, MetaData, String, Table, Text, create_engine, delete, insert, select, update
from sqlalchemy.engine import Engine

BASE_DIR = Path(__file__).resolve().parent

metadata = MetaData()

agendamentos = Table(
    "agendamentos",
    metadata,
    Column("protocolo", String(32), primary_key=True),
    Column("tipo_solicitacao", String(20), nullable=False),
    Column("solicitante_nome", String(200), nullable=False),
    Column("matricula_siape", String(60), nullable=False),
    Column("email", String(254), nullable=False),
    Column("vinculo_curso", String(200), nullable=False),
    Column("recurso_ou_finalidade", String(300), nullable=False),
    Column("data_desejada", String(10), nullable=False),
    Column("horario_inicio", String(5), nullable=False),
    Column("horario_fim", String(5), nullable=False),
    Column("justificativa", Text, nullable=False),
    Column("status", String(20), nullable=False, index=True),
    Column("observacao_admin", Text, nullable=False, default=""),
    Column("criado_em", String(32), nullable=False),
)

mensagens = Table(
    "mensagens",
    metadata,
    Column("id", String(32), primary_key=True),
    Column("nome", String(200), nullable=False),
    Column("email", String(254), nullable=False),
    Column("assunto", String(200), nullable=False),
    Column("mensagem", Text, nullable=False),
    Column("criado_em", String(32), nullable=False),
)

_engine: Optional[Engine] = None
_lock = threading.Lock()
_lock_aprovacao = threading.Lock()


def persistente() -> bool:
    """Falso no Render sem DATABASE_URL: o disco é apagado a cada reinício."""
    return bool(os.getenv("DATABASE_URL", "").strip()) or not os.getenv("RENDER")


def _criar_engine() -> Engine:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        return create_engine(f"sqlite:///{(BASE_DIR / 'data' / 'labmc.db').as_posix()}")
    for prefixo in ("postgres://", "postgresql://"):
        if url.startswith(prefixo):
            url = "postgresql+psycopg://" + url[len(prefixo):]
    # prepare_threshold=None mantém compatibilidade com poolers (Supabase, Neon)
    args = {"prepare_threshold": None, "connect_timeout": 10} if url.startswith("postgresql+psycopg://") else {}
    return create_engine(url, pool_pre_ping=True, connect_args=args)


def usar_engine(engine: Optional[Engine]) -> None:
    """Troca o banco em uso (usado nos testes)."""
    global _engine
    if engine is not None:
        metadata.create_all(engine)
    _engine = engine


@contextmanager
def _conexao():
    # A conexão é aberta no primeiro uso: se o banco cair, o restante do site continua no ar.
    if _engine is None:
        with _lock:
            if _engine is None:
                usar_engine(_criar_engine())
    with _engine.begin() as con:
        yield con


def criar_agendamento(registro: Dict[str, str]) -> None:
    with _conexao() as con:
        con.execute(insert(agendamentos).values(**registro))


def listar_agendamentos(status: Optional[str] = None) -> List[dict]:
    consulta = select(agendamentos).order_by(agendamentos.c.criado_em.desc())
    if status:
        consulta = consulta.where(agendamentos.c.status == status)
    with _conexao() as con:
        return [dict(r) for r in con.execute(consulta).mappings()]


def buscar_agendamento(protocolo: str) -> Optional[dict]:
    with _conexao() as con:
        linha = con.execute(select(agendamentos).where(agendamentos.c.protocolo == protocolo)).mappings().first()
        return dict(linha) if linha else None


def decidir_agendamento(protocolo: str, status: str, observacao: str) -> bool:
    with _conexao() as con:
        res = con.execute(
            update(agendamentos)
            .where(agendamentos.c.protocolo == protocolo)
            .values(status=status, observacao_admin=observacao)
        )
        return res.rowcount > 0


def aprovar_agendamento(
    protocolo: str, observacao: str, motivo_recusa: Callable[[dict, List[dict]], Optional[str]]
) -> Optional[str]:
    """Aprova se couber na agenda; senão devolve o motivo. Lança KeyError se o protocolo não existir.

    A trava impede que duas aprovações simultâneas ocupem a mesma vaga.
    """
    with _lock_aprovacao:
        pedido = buscar_agendamento(protocolo)
        if pedido is None:
            raise KeyError(protocolo)
        motivo = motivo_recusa(pedido, listar_agendamentos("APROVADO"))
        if motivo is None:
            decidir_agendamento(protocolo, "APROVADO", observacao)
        return motivo


def excluir_agendamento(protocolo: str) -> bool:
    with _conexao() as con:
        return con.execute(delete(agendamentos).where(agendamentos.c.protocolo == protocolo)).rowcount > 0


def criar_mensagem(registro: Dict[str, str]) -> None:
    with _conexao() as con:
        con.execute(insert(mensagens).values(**registro))


def listar_mensagens() -> List[dict]:
    with _conexao() as con:
        return [dict(r) for r in con.execute(select(mensagens).order_by(mensagens.c.criado_em.desc())).mappings()]


def excluir_mensagem(id_mensagem: str) -> bool:
    with _conexao() as con:
        return con.execute(delete(mensagens).where(mensagens.c.id == id_mensagem)).rowcount > 0
