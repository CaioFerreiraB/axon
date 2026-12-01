"""O uso de uma resposta no formato da API (ADR-067). Puro.

Dois formatos do mesmo `RequestUsage`: o de `x_axon.usage` — tokens, custo em texto decimal (como em
`/admin/v1/usage`), moeda e se o custo ficou completo — e o `usage` padrão da OpenAI, que SDKs e clientes já leem.
"""

from __future__ import annotations

from typing import Any, Final

from axon_ai.http.domain.admin_common import decimal_text
from axon_ai.observability.api import RequestUsage

CURRENCY: Final = "USD"


def usage_json(usage: RequestUsage) -> dict[str, Any]:
    """`cost` nulo quando nenhuma chamada teve custo informado nem preço; `priced` falso quando alguma parte ficou sem
    custo — aí `cost` é parcial."""
    return {
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "calls": usage.calls,
        "cost": decimal_text(usage.cost),
        "currency": CURRENCY,
        "priced": usage.priced,
    }


def openai_usage(usage: RequestUsage) -> dict[str, int]:
    """O `usage` da OpenAI: os tokens de todas as chamadas de modelo da execução (controller, geração e etapas)."""
    return {
        "prompt_tokens": usage.input_tokens,
        "completion_tokens": usage.output_tokens,
        "total_tokens": usage.input_tokens + usage.output_tokens,
    }
