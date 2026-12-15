"""Limite de requisições em memória (o portal roda em um único processo)."""

import os
import threading
import time
from collections import deque
from typing import Deque, Dict

from fastapi import HTTPException, Request


class Limitador:
    def __init__(self, maximo: int, janela_s: int):
        self.maximo = maximo
        self.janela_s = janela_s
        self._eventos: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def _recentes(self, chave: str) -> Deque[float]:
        corte = time.monotonic() - self.janela_s
        if len(self._eventos) > 5000:
            self._eventos = {k: v for k, v in self._eventos.items() if v and v[-1] > corte}
        fila = self._eventos.setdefault(chave, deque())
        while fila and fila[0] <= corte:
            fila.popleft()
        return fila

    def excedido(self, chave: str) -> bool:
        with self._lock:
            return len(self._recentes(chave)) >= self.maximo

    def registrar(self, chave: str) -> None:
        with self._lock:
            self._recentes(chave).append(time.monotonic())

    def consumir(self, chave: str) -> None:
        with self._lock:
            fila = self._recentes(chave)
            if len(fila) >= self.maximo:
                raise HTTPException(status_code=429, detail="Muitas solicitações. Aguarde alguns minutos e tente novamente.")
            fila.append(time.monotonic())

    def limpar(self) -> None:
        with self._lock:
            self._eventos.clear()


def ip_cliente(request: Request) -> str:
    """No Render o acesso passa pela Cloudflare, que define CF-Connecting-IP.

    Fora do Render o cabeçalho é ignorado, pois qualquer cliente poderia forjá-lo.
    """
    if os.getenv("RENDER"):
        ip = request.headers.get("cf-connecting-ip")
        if ip:
            return ip.strip()
    return request.client.host if request.client else "desconhecido"


# Limites folgados: na rede da universidade, muitos alunos compartilham o mesmo IP.
falhas_login = Limitador(10, 15 * 60)
agendamentos = Limitador(20, 60 * 60)
contato = Limitador(10, 60 * 60)
consultas = Limitador(40, 10 * 60)
chat_por_ip = Limitador(40, 10 * 60)
chat_total = Limitador(int(os.getenv("CHAT_DAILY_LIMIT") or "500"), 24 * 60 * 60)

TODOS = (falhas_login, agendamentos, contato, consultas, chat_por_ip, chat_total)
