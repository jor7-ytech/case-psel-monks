"""
Lock por session_id para serializar requests concorrentes da mesma sessao.

Motivacao: o `MemorySaver` da LangGraph nao garante atomicidade em escritas
concorrentes na mesma `thread_id`. Sob carga (multiplas requests da mesma
sessao chegando em paralelo), o estado do checkpointer pode ficar inconsistente
(mensagens orfas, total_messages impar, contexto corrompido).

A solucao eh um lock por session_id: requests da mesma sessao sao serializados
(uma de cada vez), mas sessoes diferentes continuam paralelas.
"""

import threading
import weakref
from contextlib import contextmanager
from typing import Iterator

# WeakValueDictionary garante que locks de sessoes inativas sao coletados pelo GC.
# Sem isso, criariamos um lock por session_id e nunca limpariamos.
_locks: weakref.WeakValueDictionary[str, threading.Lock] = weakref.WeakValueDictionary()
_locks_mutex = threading.Lock()


def _get_lock(session_id: str) -> threading.Lock:
    with _locks_mutex:
        lock = _locks.get(session_id)
        if lock is None:
            lock = threading.Lock()
            _locks[session_id] = lock
        return lock


@contextmanager
def session_lock(session_id: str) -> Iterator[None]:
    """Adquire lock exclusivo para a sessao. Sessoes diferentes nao bloqueiam."""
    if not session_id:
        # Sem session_id, nao ha o que serializar
        yield
        return
    lock = _get_lock(session_id)
    lock.acquire()
    try:
        yield
    finally:
        lock.release()
