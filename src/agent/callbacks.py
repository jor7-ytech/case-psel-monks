from collections.abc import Callable
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler


class BQStatusCallback(BaseCallbackHandler):
    """Chama update_fn uma unica vez quando a primeira tool BigQuery inicia."""

    def __init__(self, update_fn: Callable[[], None]) -> None:
        self._update_fn = update_fn
        self._called = False

    def on_tool_start(self, serialized: dict[str, Any], input_str: str, **kwargs: Any) -> None:
        if not self._called:
            self._update_fn()
            self._called = True
