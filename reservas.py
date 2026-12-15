"""Regras de disponibilidade das máquinas e do espaço do laboratório.

Só pedidos APROVADOS ocupam horário. A agenda semanal fixa e as datas fechadas também bloqueiam, e uma
reserva do espaço inteiro (aula, evento) impede o uso avulso das máquinas, e vice-versa.
Horários são textos "HH:MM", que podem ser comparados diretamente.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional

PADRAO = {
    "abertura": "08:00",
    "fechamento": "21:00",
    "maquinas": [
        {"nome": "Estação GPU NVIDIA CUDA (Processamento Paralelo)", "quantidade": 1},
        {"nome": "PC Simulação CFD (OpenFOAM / ParaView / Malhas)", "quantidade": 1},
        {"nome": "PC Bancada Linux (Python / Ciência de Dados / TCC)", "quantidade": 15},
    ],
    "fechamentos": [],
}
DIAS = ("segunda", "terca", "quarta", "quinta", "sexta")


@dataclass(frozen=True)
class Bloqueio:
    dia: int
    inicio: str
    fim: str
    atividade: str


@dataclass(frozen=True)
class Fechamento:
    inicio: date
    fim: date
    motivo: str


@dataclass(frozen=True)
class Regras:
    abertura: str
    fechamento: str
    maquinas: Dict[str, int]
    bloqueios: List[Bloqueio]
    fechamentos: List[Fechamento]


def _hora(texto: str) -> str:
    m = re.fullmatch(r"\s*(\d{1,2})\s*[h:]\s*(\d{2})?\s*", str(texto), re.IGNORECASE)
    if not m or int(m.group(1)) > 23 or int(m.group(2) or 0) > 59:
        raise ValueError(f'Horário inválido: "{texto}". Use o formato 08h00 - 12h00.')
    return f"{int(m.group(1)):02d}:{m.group(2) or '00'}"


def _intervalo(texto: str) -> tuple:
    partes = re.split(r"\s*(?:-|–|às|as|a)\s*", texto.strip(), flags=re.IGNORECASE)
    if len(partes) != 2:
        raise ValueError(f'Horário inválido: "{texto}". Use o formato 08h00 - 12h00.')
    inicio, fim = _hora(partes[0]), _hora(partes[1])
    if fim <= inicio:
        raise ValueError(f'Horário inválido: "{texto}". O término deve ser depois do início.')
    return inicio, fim


def _dia(nome: str) -> int:
    simples = unicodedata.normalize("NFD", str(nome)).encode("ascii", "ignore").decode().lower()
    for i, dia in enumerate(DIAS):
        if simples.startswith(dia):
            return i
    raise ValueError(f'Dia inválido na agenda: "{nome}".')


def _fechamento(item: dict) -> Fechamento:
    motivo = str(item.get("motivo") or "").strip()
    if not motivo or len(motivo) > 100:
        raise ValueError("Informe o motivo da data fechada (até 100 caracteres).")
    try:
        inicio = date.fromisoformat(item["inicio"])
        fim = date.fromisoformat(item.get("fim") or item["inicio"])
    except (KeyError, TypeError, ValueError):
        raise ValueError(f'Data inválida em "{motivo}".') from None
    if fim < inicio:
        raise ValueError(f'Em "{motivo}", a data final deve ser igual ou posterior à inicial.')
    return Fechamento(inicio, fim, motivo)


def carregar_regras(conteudo: dict) -> Regras:
    """Lê as regras do conteúdo do portal. Lança ValueError se algo estiver inválido."""
    cfg = {**PADRAO, **(conteudo.get("reservas") or {})}
    abertura, fechamento = _hora(cfg["abertura"]), _hora(cfg["fechamento"])
    if fechamento <= abertura:
        raise ValueError("O fechamento deve ser depois da abertura.")

    maquinas = {}
    for m in cfg["maquinas"]:
        quantidade = m.get("quantidade")
        if not m.get("nome") or type(quantidade) is not int or not 0 <= quantidade <= 500:
            raise ValueError("Informe o nome e a quantidade (0 a 500) de cada tipo de máquina.")
        maquinas[m["nome"]] = quantidade

    bloqueios = []
    for dia in conteudo.get("agenda") or []:
        for turno in ("manha", "tarde"):
            horario = str(dia.get(f"{turno}_horario") or "").strip()
            atividade = str(dia.get(f"{turno}_atividade") or "").strip()
            if horario and atividade and dia.get(f"{turno}_bloqueia", True):
                bloqueios.append(Bloqueio(_dia(dia.get("dia")), *_intervalo(horario), atividade))
    fechamentos = [_fechamento(f) for f in cfg["fechamentos"] or []]
    return Regras(abertura, fechamento, maquinas, bloqueios, fechamentos)


def _sobrepoe(inicio: str, fim: str, outro_inicio: str, outro_fim: str) -> bool:
    return inicio < outro_fim and outro_inicio < fim


def _ocupadas(nome: str, inicio: str, fim: str, reservas: List[dict]) -> int:
    """Maior número de máquinas do tipo em uso ao mesmo tempo dentro do intervalo."""
    do_tipo = [r for r in reservas if r["recurso_ou_finalidade"] == nome]
    momentos = {inicio} | {r["horario_inicio"] for r in do_tipo if inicio < r["horario_inicio"] < fim}
    return max(sum(r["horario_inicio"] <= m < r["horario_fim"] for r in do_tipo) for m in momentos)


def _no_intervalo(dia: str, inicio: str, fim: str, aprovados: List[dict]) -> List[dict]:
    return [
        r for r in aprovados
        if r["data_desejada"] == dia and _sobrepoe(inicio, fim, r["horario_inicio"], r["horario_fim"])
    ]


def _bloqueio_fixo(regras: Regras, dia: date, inicio: str, fim: str) -> Optional[Bloqueio]:
    return next(
        (b for b in regras.bloqueios if b.dia == dia.weekday() and _sobrepoe(inicio, fim, b.inicio, b.fim)), None
    )


def _fechado(regras: Regras, dia: date) -> Optional[str]:
    return next((f.motivo for f in regras.fechamentos if f.inicio <= dia <= f.fim), None)


def motivo_indisponivel(regras: Regras, pedido: dict, aprovados: List[dict]) -> Optional[str]:
    """Explica por que o pedido não cabe na agenda, ou devolve None se couber."""
    dia = date.fromisoformat(pedido["data_desejada"])
    inicio, fim = pedido["horario_inicio"], pedido["horario_fim"]
    if dia.weekday() > 4:
        return "O laboratório funciona de segunda a sexta-feira."
    fechado = _fechado(regras, dia)
    if fechado:
        return f"O laboratório estará fechado nesta data: {fechado}."
    if inicio < regras.abertura or fim > regras.fechamento:
        return f"O laboratório funciona das {regras.abertura} às {regras.fechamento}."
    fixo = _bloqueio_fixo(regras, dia, inicio, fim)
    if fixo:
        return f"Horário reservado na agenda semanal: {fixo.atividade} ({fixo.inicio} às {fixo.fim})."

    outros = [r for r in aprovados if r["protocolo"] != pedido.get("protocolo")]
    reservas = _no_intervalo(pedido["data_desejada"], inicio, fim, outros)
    if any(r["tipo_solicitacao"] == "espaco" for r in reservas):
        return "O laboratório já está reservado para uma atividade nesse horário."
    if pedido["tipo_solicitacao"] == "espaco":
        return "Já existem máquinas reservadas nesse horário." if reservas else None

    nome = pedido["recurso_ou_finalidade"]
    if nome not in regras.maquinas:
        return "Este tipo de máquina não está disponível para reserva."
    if _ocupadas(nome, inicio, fim, reservas) >= regras.maquinas[nome]:
        return "Não há máquina desse tipo livre nesse horário."
    return None


def _horas(regras: Regras) -> List[tuple]:
    base = datetime(2000, 1, 1)
    atual = datetime.combine(base, datetime.strptime(regras.abertura, "%H:%M").time())
    final = datetime.combine(base, datetime.strptime(regras.fechamento, "%H:%M").time())
    faixas = []
    while atual < final:
        proxima = min(atual + timedelta(hours=1), final)
        faixas.append((atual.strftime("%H:%M"), proxima.strftime("%H:%M")))
        atual = proxima
    return faixas


def _faixa(regras: Regras, dia: date, inicio: str, fim: str, aprovados: List[dict]) -> dict:
    """Situação de um intervalo do dia, sem nenhum dado de quem reservou."""
    faixa = {"inicio": inicio, "fim": fim, "situacao": "aberto", "espaco": False,
             "maquinas": {nome: 0 for nome in regras.maquinas}}
    fixo = _bloqueio_fixo(regras, dia, inicio, fim)
    if _fechado(regras, dia):
        faixa["situacao"] = "fechado"
    elif fixo:
        faixa.update(situacao="fixo", atividade=fixo.atividade)
    else:
        reservas = _no_intervalo(dia.isoformat(), inicio, fim, aprovados)
        faixa["espaco"] = not reservas
        if not any(r["tipo_solicitacao"] == "espaco" for r in reservas):
            faixa["maquinas"] = {
                nome: max(0, total - _ocupadas(nome, inicio, fim, reservas))
                for nome, total in regras.maquinas.items()
            }
    return faixa


def semana(regras: Regras, referencia: date, aprovados: List[dict], agora: datetime) -> dict:
    """Disponibilidade de segunda a sexta, hora a hora, para o calendário de pedidos."""
    segunda = referencia - timedelta(days=referencia.weekday())
    dias = []
    for i in range(5):
        dia = segunda + timedelta(days=i)
        faixas = []
        for inicio, fim in _horas(regras):
            if (dia.isoformat(), inicio) <= (agora.date().isoformat(), agora.strftime("%H:%M")):
                faixas.append({"inicio": inicio, "fim": fim, "situacao": "passado", "espaco": False,
                               "maquinas": {nome: 0 for nome in regras.maquinas}})
            else:
                faixas.append(_faixa(regras, dia, inicio, fim, aprovados))
        dias.append({"data": dia.isoformat(), "fechado": _fechado(regras, dia), "faixas": faixas})
    return {"maquinas": regras.maquinas, "dias": dias}


def _momento(regras: Regras, aprovados: List[dict], agora: datetime) -> dict:
    """O que está acontecendo no laboratório neste minuto."""
    dia, hora = agora.date(), agora.strftime("%H:%M")
    momento = {"data": dia.isoformat(), "hora": hora, "situacao": "fechado", "atividade": None, "ate": None,
               "maquinas": {nome: 0 for nome in regras.maquinas}}
    if dia.weekday() > 4 or _fechado(regras, dia) or not regras.abertura <= hora < regras.fechamento:
        return momento
    # O minuto atual é o intervalo [hora, hora + 1 min).
    fim = (agora + timedelta(minutes=1)).strftime("%H:%M") if hora < "23:59" else "24:00"
    fixo = _bloqueio_fixo(regras, dia, hora, fim)
    evento = next((r for r in _no_intervalo(dia.isoformat(), hora, fim, aprovados)
                   if r["tipo_solicitacao"] == "espaco"), None)
    if fixo:
        momento.update(situacao="atividade", atividade=fixo.atividade, ate=fixo.fim)
    elif evento:
        momento.update(situacao="atividade", atividade="Espaço reservado", ate=evento["horario_fim"])
    else:
        momento.update(situacao="aberto", ate=regras.fechamento,
                       maquinas=_faixa(regras, dia, hora, fim, aprovados)["maquinas"])
    return momento


def ocupacao(regras: Regras, aprovados: List[dict], agora: datetime) -> dict:
    """Situação atual, próxima abertura, próximo horário livre e os próximos cinco dias úteis."""
    hoje, hora = agora.date(), agora.strftime("%H:%M")
    aprovados = [r for r in aprovados if r["data_desejada"] >= hoje.isoformat()]
    dias, abre, proximo = [], None, None
    for i in range(90):
        dia = hoje + timedelta(days=i)
        horas = [(a, b) for a, b in _horas(regras) if dia > hoje or b > hora]
        if dia.weekday() > 4 or not horas:
            continue
        fechado = _fechado(regras, dia)
        faixas = [{**_faixa(regras, dia, a, b, aprovados), "em_curso": dia == hoje and a <= hora} for a, b in horas]
        if len(dias) < 5:
            dias.append({"data": dia.isoformat(), "fechado": fechado, "faixas": faixas})
        if not abre and not fechado and not faixas[0]["em_curso"]:
            abre = {"data": dia.isoformat(), "hora": faixas[0]["inicio"]}
        if not proximo:
            livre = next((f for f in faixas if not f["em_curso"] and any(f["maquinas"].values())), None)
            if livre:
                proximo = {"data": dia.isoformat(), **{c: livre[c] for c in ("inicio", "fim", "maquinas")}}
        if len(dias) == 5 and abre and proximo:
            break
    return {"agora": _momento(regras, aprovados, agora), "abre": abre, "proximo": proximo,
            "maquinas": regras.maquinas, "dias": dias}
