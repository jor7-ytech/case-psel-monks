import hashlib
import logging

from redis import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


class MessageDebouncer:
    """Evita mensagens duplicadas dentro de uma janela de TTL usando Redis SETNX.

    Fail-open: se Redis estiver inacessivel, retorna False (deixa passar).
    Debounce eh otimizacao de UX (anti-double-click), nao defesa de seguranca,
    entao falha de Redis nao deve derrubar o sistema.
    """

    def __init__(self, redis_url: str, ttl_seconds: int = 3) -> None:
        self._redis = Redis.from_url(redis_url, decode_responses=True, socket_timeout=2)
        self._ttl = ttl_seconds

    def is_duplicate(self, session_id: str, message: str) -> bool:
        msg_hash = hashlib.md5(message.encode()).hexdigest()
        key = f"debounce:{session_id}:{msg_hash}"
        try:
            result = self._redis.set(key, "1", nx=True, ex=self._ttl)
        except RedisError as exc:
            logger.warning("Redis indisponivel, debounce desligado (fail-open): %s", exc)
            return False
        return result is None
