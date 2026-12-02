"""Seams da spec 009: Trace Sink (emissão) e Trace (consulta).

Contrato em specs/009-core-observability-evaluation/contracts/trace-api.md.

Único módulo da 009 que outros módulos importam. Depende só da stdlib e da API pública de `axon_ai_contracts`: nenhum
tipo de biblioteca de observabilidade aparece aqui (FR-013, research R1). Acrescentar um tipo de evento é acrescentar
uma dataclass e um membro de `TraceEvent` — a assinatura de `emit` não muda.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Final, Literal, Protocol

from axon_ai_contracts import Attachment, Chart, JSONValue


class TraceQueryUnavailable(RuntimeError):
    """O backend configurado não oferece consulta de trace (research R5)."""


def _require_text(field: str, value: str) -> None:
    if not value.strip():
        raise ValueError(f"{field} não pode ser vazio")


def _require_aware(field: str, value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} precisa ter timezone")


def _require_non_negative(field: str, value: float | None) -> None:
    if value is not None and value < 0:
        raise ValueError(f"{field} não pode ser negativo")


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionStarted:
    """Começo de uma execução.

    `reference_time` é a data de referência da execução (ADR-013), não o instante do evento. `subject` é quem pediu
    (`user:…`/`svc:…`, o `Principal` do grant), acrescentado pelo ADR-067 para o uso por usuário; ausente em quem emite
    sem grant.
    """

    request_id: str
    assistant: str
    flow: str
    packs: tuple[str, ...] = ()
    reference_time: datetime
    subject: str | None = None

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        _require_text("assistant", self.assistant)
        _require_text("flow", self.flow)
        _require_aware("reference_time", self.reference_time)
        if self.subject is not None:
            _require_text("subject", self.subject)


@dataclass(frozen=True, slots=True, kw_only=True)
class ModelCall:
    """Uma chamada de provider de modelo. `role` é texto: o vocabulário de papéis é da 006.

    `cost_usd` é o custo que o provider **informou** na resposta (o OpenRouter informa), acrescentado sob o ADR-035;
    ausente quando ele não informa — aí o relatório de uso calcula pela tabela de preços.
    """

    request_id: str
    role: str
    provider: str
    model: str
    duration_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None
    finish_reason: str | None = None
    cost_usd: float | None = None

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        _require_text("role", self.role)
        _require_text("provider", self.provider)
        _require_text("model", self.model)
        _require_non_negative("duration_ms", self.duration_ms)
        _require_non_negative("input_tokens", self.input_tokens)
        _require_non_negative("output_tokens", self.output_tokens)
        _require_non_negative("cost_usd", self.cost_usd)
        if self.cost_usd is not None and self.cost_usd != self.cost_usd:  # NaN, sem importar `math`
            raise ValueError("cost_usd não pode ser NaN")


@dataclass(frozen=True, slots=True, kw_only=True)
class ValidationRun:
    """Execução de um validator de pack."""

    request_id: str
    pack: str
    validator: str
    ok: bool
    issues: tuple[str, ...] = ()
    flags: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        _require_text("pack", self.pack)
        _require_text("validator", self.validator)


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionError:
    """Erro durante a execução. `message` é texto livre — é redigido e truncado na serialização (FR-002)."""

    request_id: str
    stage: str
    kind: str
    message: str

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        _require_text("stage", self.stage)
        _require_text("kind", self.kind)


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionFinished:
    """Fim de uma execução. `reason` é livre: o vocabulário de desfechos é interno da 005 (research R2)."""

    request_id: str
    ok: bool
    duration_ms: float
    reason: str | None = None

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        _require_non_negative("duration_ms", self.duration_ms)


@dataclass(frozen=True, slots=True, kw_only=True)
class AttachmentInfo:
    """O que o trace, o uso e a auditoria guardam de uma imagem: id, tipo e tamanho, nunca os bytes (ADR-044)."""

    id: str
    mime: str
    size_bytes: int

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        _require_text("mime", self.mime)
        _require_non_negative("size_bytes", self.size_bytes)


def attachment_info(attachment: Attachment) -> AttachmentInfo:
    return AttachmentInfo(id=attachment.id, mime=attachment.mime, size_bytes=len(attachment.data))


@dataclass(frozen=True, slots=True, kw_only=True)
class ChartInfo:
    """O que o trace guarda de um gráfico: id, tipo e tamanho, nunca os dados nem os textos (ADR-052)."""

    id: str
    kind: str
    series: int
    points: int

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        _require_text("kind", self.kind)
        _require_non_negative("series", self.series)
        _require_non_negative("points", self.points)


def chart_info(chart: Chart) -> ChartInfo:
    return ChartInfo(
        id=chart.id,
        kind=chart.kind,
        series=len(chart.series),
        points=sum(len(item.points) for item in chart.series),
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class ToolCall:
    """Uma chamada de tool pelo gateway (004 FR-014). Sem argumentos nem conteúdo: o trace não guarda dado de usuário;
    a auditoria guarda os de escrita. `kind` é `None` quando a tool não existe no catálogo."""

    request_id: str
    tool: str
    kind: str | None
    status: str
    duration_ms: float
    size_bytes: int
    truncated: bool = False
    attachments: tuple[AttachmentInfo, ...] = ()
    """As imagens do resultado (ADR-044); `size_bytes` continua sendo o do texto."""
    charts: tuple[ChartInfo, ...] = ()
    """Os gráficos do resultado (ADR-052), só o resumo."""

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        _require_text("tool", self.tool)
        _require_text("status", self.status)
        _require_non_negative("duration_ms", self.duration_ms)
        _require_non_negative("size_bytes", self.size_bytes)


type DecisionAction = Literal["tool", "answer", "invalid", "limit", "view_image"]

_DECISION_ACTIONS: Final[frozenset[str]] = frozenset({"tool", "answer", "invalid", "limit", "view_image"})
_LIMIT_REASONS: Final[frozenset[str]] = frozenset({"iterations", "context"})


@dataclass(frozen=True, slots=True, kw_only=True)
class ControllerDecision:
    """Uma decisão do controller no loop `agentic` (005 FR-016), acrescentada sob o ADR-017.

    Nunca leva argumentos de tool nem saída do modelo: só a iteração, a ação, o nome pedido (em `tool`) e um motivo
    curto escrito pelo motor (em `invalid` e `limit`). `iteration` 0 só existe em `limit`, quando o teto de contexto
    impede até a primeira chamada.

    `view_image` (ADR-044, item 8): o controller marcou imagens da resposta anterior para a geração — no loop, uma por
    iteração; na etapa `image_gate` do `chat` e do `rag_first`, as escolhidas de uma vez, possivelmente nenhuma. Os ids
    vão em `images`, no lugar do nome da tool.
    """

    request_id: str
    iteration: int
    action: DecisionAction
    tool: str | None = None
    reason: str | None = None
    images: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        if self.action not in _DECISION_ACTIONS:
            raise ValueError(f"ação desconhecida: {self.action!r}")
        if isinstance(self.iteration, bool) or not isinstance(self.iteration, int) or self.iteration < 0:
            raise ValueError(f"iteration precisa ser inteiro não negativo: {self.iteration!r}")
        if self.iteration == 0 and self.action != "limit":
            raise ValueError("iteration 0 só existe na ação limit")
        if (self.action == "tool") != (self.tool is not None):
            raise ValueError("tool é obrigatório na ação tool e ausente nas outras")
        if self.tool is not None:
            _require_text("tool", self.tool)
        if (self.action in ("invalid", "limit")) != (self.reason is not None):
            raise ValueError("reason é obrigatório nas ações invalid e limit e ausente nas outras")
        if self.reason is not None:
            _require_text("reason", self.reason)
        if self.action == "limit" and self.reason not in _LIMIT_REASONS:
            raise ValueError(f"motivo de limite desconhecido: {self.reason!r}")
        if (self.action == "view_image") != (self.images is not None):
            raise ValueError("images é obrigatório na ação view_image (vazio vale) e ausente nas outras")
        if self.images is not None:
            object.__setattr__(self, "images", tuple(self.images))
            for image in self.images:
                _require_text("images", image)


type GateRoute = Literal["generate", "controller", "fallback"]

_GATE_ROUTES: Final[frozenset[str]] = frozenset({"generate", "controller", "fallback"})


def _require_count(field: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field} precisa ser inteiro não negativo: {value!r}")


@dataclass(frozen=True, slots=True, kw_only=True)
class CoverageGate:
    """A decisão do portão de cobertura do `rag_first` (005 FR-007, research R39), acrescentada sob o ADR-017.

    Sem texto nem identificador de trecho: as contagens de candidatos e de trechos, o melhor score dos trechos, o
    limiar do operador (`None` = sem limiar), se cobriu e a rota — `generate` (com os trechos), `controller` (escalada
    para o loop) ou `fallback` (geração sem trechos). É o que a 105 lê para calibrar o limiar.
    """

    request_id: str
    candidates: int
    passages: int
    best_score: float | None
    threshold: float | None
    covered: bool
    route: GateRoute

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        _require_count("candidates", self.candidates)
        _require_count("passages", self.passages)
        if self.passages > self.candidates:
            raise ValueError(f"passages ({self.passages}) maior que candidates ({self.candidates})")
        if (self.best_score is None) != (self.passages == 0):
            raise ValueError("best_score existe exatamente quando há trechos")
        if self.best_score is not None and self.best_score != self.best_score:  # NaN, sem importar `math`
            raise ValueError("best_score não pode ser NaN")
        if self.threshold is not None and not 0.0 <= self.threshold <= 1.0:
            raise ValueError(f"threshold fora de [0, 1]: {self.threshold!r}")
        if self.route not in _GATE_ROUTES:
            raise ValueError(f"rota desconhecida: {self.route!r}")
        if self.covered != (self.route == "generate"):
            raise ValueError("covered vale exatamente quando a rota é generate")


@dataclass(frozen=True, slots=True, kw_only=True)
class RetrievedChunk:
    """Um trecho num evento `Retrieval`: identificador, score e a proveniência do `Chunk` (001). `text` só nos
    entregues à geração — o que o modelo viu, para o juiz da avaliação —, cortado e redigido na serialização."""

    chunk_id: str
    score: float
    document: str
    version: str | None = None
    status: str | None = None
    section: str | None = None
    page: int | None = None
    text: str | None = None

    def __post_init__(self) -> None:
        _require_text("chunk_id", self.chunk_id)
        _require_text("document", self.document)
        if isinstance(self.score, bool) or not isinstance(self.score, int | float):
            raise TypeError(f"score precisa ser número: {self.score!r}")
        if self.score != self.score:  # NaN, sem importar `math`
            raise ValueError("score não pode ser NaN")
        if self.page is not None and self.page < 1:
            raise ValueError("page precisa ser >= 1")


@dataclass(frozen=True, slots=True, kw_only=True)
class Retrieval:
    """Os trechos de uma execução (009 Fase 6, research R15), acrescentado sob o ADR-017: candidatos (`retrieved`),
    reordenados (`reranked`) e entregues à geração (`delivered`), como a Turn View os projeta. Emitido pela 005 na
    validação; é o que o harness de avaliação lê para medir recuperação e rerank. Só os entregues levam texto."""

    request_id: str
    retrieved: tuple[RetrievedChunk, ...] = ()
    reranked: tuple[RetrievedChunk, ...] = ()
    delivered: tuple[RetrievedChunk, ...] = ()

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        for name in ("retrieved", "reranked", "delivered"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        if any(chunk.text is not None for chunk in (*self.retrieved, *self.reranked)):
            raise ValueError("só os trechos entregues levam texto")


type ExchangeRole = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True, slots=True, kw_only=True)
class ExchangeMessage:
    """Uma mensagem enviada ao modelo: papel e texto. Partes não textuais chegam como marcador (research R35)."""

    role: ExchangeRole
    content: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ModelExchange:
    """O texto de uma chamada de modelo — as mensagens enviadas e a saída —, emitido pela 006 logo depois do `ModelCall`
    (ADR-034, research R29). É o único evento com texto de prompt e resposta: o `TraceService` o descarta com a captura
    desligada e, ligada, o entrega só a destinos que aceitam conteúdo, redigido e cortado. O primário nunca o recebe."""

    request_id: str
    role: str
    provider: str
    model: str
    messages: tuple[ExchangeMessage, ...] = ()
    output: str = ""

    def __post_init__(self) -> None:
        _require_text("request_id", self.request_id)
        _require_text("role", self.role)
        _require_text("provider", self.provider)
        _require_text("model", self.model)
        object.__setattr__(self, "messages", tuple(self.messages))


type TraceEvent = (
    ExecutionStarted
    | ModelCall
    | ModelExchange
    | ValidationRun
    | ToolCall
    | ControllerDecision
    | CoverageGate
    | Retrieval
    | ExecutionError
    | ExecutionFinished
)
"""Dados de trace que os emissores mandam. Tipo novo entra aqui sem mudar o seam."""


@dataclass(frozen=True, slots=True, kw_only=True)
class TraceRecord:
    """Um registro de trace, como o backend guarda e a consulta devolve (contracts/record-format.md)."""

    at: datetime
    type: str
    request_id: str
    attributes: Mapping[str, JSONValue]


@dataclass(frozen=True, slots=True, kw_only=True)
class Trace:
    """Os registros de uma requisição, na ordem de emissão."""

    request_id: str
    records: tuple[TraceRecord, ...] = ()


class TraceSink(Protocol):
    """Porta de emissão (ADR-013), consumida por 004, 005 e 006."""

    def emit(self, event: TraceEvent) -> None:
        """Registra um dado de trace. NUNCA levanta e NUNCA bloqueia perceptivelmente (FR-011)."""
        ...


class TraceQuery(Protocol):
    """Consulta de trace por requisição, consumida pela 008 e pelo operador."""

    def trace(self, request_id: str) -> Trace:
        """Eventos da requisição, em ordem. Levanta `TraceQueryUnavailable` se o backend não lê."""
        ...

    def dropped_events(self) -> int:
        """Eventos descartados por falha do backend desde o início do processo (FR-011)."""
        ...


# ---------------------------------------------------------------------------------------------------------------------
# Fase 9 (ADR-034; research R28 a R35): uso e custo, preços e destinos do trace
# ---------------------------------------------------------------------------------------------------------------------

type UsageGrouping = Literal["model", "assistant", "subject"]
"""`subject` agrupa por quem pediu (ADR-067); o impacto ambiental segue só por modelo ou Assistant."""
type UsageOrigin = Literal["production", "evaluation", "all"]
type SettingSource = Literal["installation", "runtime", "default"]
type PriceState = Literal["current", "superseded", "scheduled"]
type DestinationState = Literal["ok", "degraded", "off"]

MAX_REPORT_DAYS: Final = 366


def _is_subject(value: str) -> bool:
    """A forma do subject — `user:<id>` ou `svc:<id>`, sem espaço —, a mesma do `SUBJECT_PATTERN` da 003, que a 009 não
    importa (o `api.py` só usa a stdlib básica e os contratos)."""
    kind, _, name = value.partition(":")
    return kind in ("user", "svc") and bool(name) and not any(char.isspace() for char in name)


PRICE_SCALE: Final = 6
"""Casas decimais dos preços (USD por milhão de tokens) e dos custos antes da apresentação (R31)."""


class InvalidQuery(ValueError):
    def __init__(self, message: str, *, field: str) -> None:
        super().__init__(message)
        self.field = field


class InvalidPrice(ValueError):
    def __init__(self, message: str, *, field: str) -> None:
        super().__init__(message)
        self.field = field


class InvalidField(ValueError):
    def __init__(self, message: str, *, field: str) -> None:
        super().__init__(message)
        self.field = field


class InstallationDefined(ValueError):
    """Ajuste definido pela instalação (variável de ambiente): a administração só o lê (ADR-033)."""

    def __init__(self, message: str, *, field: str) -> None:
        super().__init__(message)
        self.field = field


class MasterKeyMissing(RuntimeError):
    """Sem `AXON_MASTER_KEY`, o segredo do Langfuse não pode ser gravado (ADR-033)."""


class Conflict(RuntimeError):
    """Ajustes gravados sobre uma versão desatualizada; `current_version` é a guardada."""

    def __init__(self, message: str, *, current_version: int | None = None) -> None:
        super().__init__(message)
        self.current_version = current_version


@dataclass(frozen=True, slots=True, kw_only=True)
class UsageQuery:
    """Período em dias locais (inclusivos) no fuso `tz`, agrupado por modelo, Assistant ou subject, de uma origem.

    `subject` (ADR-067) restringe o relatório às chamadas de quem pediu — `user:<id>` ou `svc:<id>` — em qualquer
    agrupamento. `subject_prefix` (ADR-068) restringe aos subjects que começam com ele (o namespace de uma chave
    delegada, `user:<s>/`); com os dois, valem juntos."""

    start: date
    end: date
    tz: str = "UTC"
    by: UsageGrouping = "model"
    origin: UsageOrigin = "production"
    subject: str | None = None
    subject_prefix: str | None = None

    def __post_init__(self) -> None:
        if self.start > self.end:
            raise InvalidQuery("o início do período é depois do fim", field="start")
        if (self.end - self.start).days + 1 > MAX_REPORT_DAYS:
            raise InvalidQuery(f"o período passa de {MAX_REPORT_DAYS} dias", field="end")
        if self.by not in ("model", "assistant", "subject"):
            raise InvalidQuery(f"agrupamento desconhecido: {self.by!r}", field="by")
        if self.origin not in ("production", "evaluation", "all"):
            raise InvalidQuery(f"origem desconhecida: {self.origin!r}", field="origin")
        if not self.tz.strip():
            raise InvalidQuery("fuso vazio", field="tz")
        if self.subject is not None and not _is_subject(self.subject):
            raise InvalidQuery(f"subject precisa ser 'user:<id>' ou 'svc:<id>': {self.subject!r}", field="subject")
        if self.subject_prefix is not None and not _is_subject(self.subject_prefix):
            raise InvalidQuery(
                f"prefixo de subject precisa ser 'user:…' ou 'svc:…': {self.subject_prefix!r}", field="subject"
            )

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1


@dataclass(frozen=True, slots=True, kw_only=True)
class UsageRow:
    """Uso de uma chave num dia ou no período. `key` = `provider/model`, o Assistant ou o subject; `None` = fora de
    Assistant ou, por subject, chamada gravada antes do ADR-067.
    `cost` ausente quando falta preço vigente em algum dia da linha (`priced` falso)."""

    key: str | None
    calls: int = 0
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost: Decimal | None = None
    priced: bool = True


@dataclass(frozen=True, slots=True, kw_only=True)
class UsageDay:
    day: date
    rows: tuple[UsageRow, ...] = ()
    requests: int = 0
    """Requisições distintas do dia (ADR-036): somar as linhas por modelo contaria duas vezes a que usa dois."""


@dataclass(frozen=True, slots=True, kw_only=True)
class UsageReport:
    query: UsageQuery
    days: tuple[UsageDay, ...] = ()
    totals: tuple[UsageRow, ...] = ()
    total_cost: Decimal | None = None
    requests: int = 0
    """Requisições distintas que chamaram algum modelo no período (somar por modelo contaria duas vezes)."""
    incomplete: bool = False
    """Algum modelo usado no período não tinha preço vigente: o custo total é parcial."""
    previous_total_cost: Decimal | None = None
    """Custo do período de mesmo tamanho imediatamente anterior, para a comparação."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Price:
    """USD por milhão de tokens de entrada e de saída, vigente a partir de `effective_from` (R31)."""

    provider: str
    model: str
    usd_per_mtok_in: Decimal
    usd_per_mtok_out: Decimal
    effective_from: date
    created_by: str
    created_at: datetime
    state: PriceState = "current"


@dataclass(frozen=True, slots=True, kw_only=True)
class DestinationSettingsView:
    """Os ajustes dos destinos com a origem de cada campo (ADR-033). Nunca traz o segredo do Langfuse."""

    langfuse_enabled: bool = False
    langfuse_host: str | None = None
    langfuse_public_key: str | None = None
    langfuse_secret_set: bool = False
    capture_content: bool = False
    sources: Mapping[str, SettingSource] = field(default_factory=dict)
    version: int = 0


@dataclass(frozen=True, slots=True, kw_only=True)
class DestinationHealth:
    name: str
    state: DestinationState
    dropped_24h: int = 0
    last_error: str | None = None
    last_sent_at: datetime | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ConnectionCheck:
    ok: bool
    detail: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ObservabilityErasureReport:
    """O que a troca pelo pseudônimo mudou na 009 (ADR-059; research R53). Repetida, vai a zero."""

    prices: int = 0
    """Preços cujo autor (`created_by`) era o subject."""
    destination_settings: int = 0
    """Os ajustes dos destinos, se o subject foi o último autor (0 ou 1)."""
    usage_rows: int = 0
    """Linhas de uso (chamadas e execuções) em que o subject era quem pediu (ADR-067): os números ficam."""


class ObservabilityErasure(Protocol):
    """Troca o subject de uma conta apagada pelo pseudônimo no autor dos preços e dos ajustes de destino (ADR-059) e
    em quem pediu, nas linhas de uso (ADR-067) —
    consumido pela 011, que o liga ao apagamento de contas da 012. Nada é apagado; valores, vigência, instantes e a
    versão dos ajustes ficam.

    Não confere quem pede: a autorização é de quem chama (FR-031). Idempotente.
    """

    async def erase_subject(self, subject: str, *, pseudonym: str) -> ObservabilityErasureReport:
        """`subject` fora de `user:…`/`svc:…` levanta `InvalidField(field="subject")`; `pseudonym` fora de
        `deleted:<16 hex>`, `InvalidField(field="pseudonym")` — os dois antes de tocar os dados (FR-032)."""
        ...


class UsageReportSeam(Protocol):
    """Relatório de uso e custo — consumido pela 008 (superfície de administração)."""

    async def report(self, query: UsageQuery) -> UsageReport: ...


@dataclass(frozen=True, slots=True, kw_only=True)
class RequestUsage:
    """O uso de uma requisição (ADR-067): todas as chamadas de modelo da execução, somadas.

    `cost` é o informado pelo provider (ADR-035) mais, pela tabela de preços do dia, os tokens das chamadas sem custo
    informado; `None` se nenhuma parte teve custo. `priced` falso: alguma parte ficou sem custo, e `cost` é parcial."""

    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost: Decimal | None = None
    priced: bool = True


class RequestUsageSeam(Protocol):
    """O uso de cada resposta (ADR-067) — consumido pela 008, que o devolve em `x_axon.usage`."""

    async def take(self, request_id: str) -> RequestUsage | None:
        """O uso da requisição, retirado: uma segunda chamada devolve `None`. `None` também quando a execução não
        chamou modelo nenhum ou já expirou. Chamado depois do evento final, quando todas as chamadas já passaram."""
        ...


class PriceBook(Protocol):
    """Tabela de preços com vigência — consumida pela 008."""

    async def prices(self) -> tuple[Price, ...]: ...

    async def add_price(
        self,
        *,
        provider: str,
        model: str,
        usd_per_mtok_in: Decimal,
        usd_per_mtok_out: Decimal,
        effective_from: date,
        actor: str,
    ) -> Price: ...

    async def unpriced_models(self, *, start: date, end: date) -> tuple[str, ...]:
        """Modelos usados no período sem preço vigente em algum dia dele."""
        ...


class TraceDestinations(Protocol):
    """Ajustes do Langfuse e da captura de conteúdo, e a saúde dos destinos — consumido pela 008 e pela 011."""

    async def settings(self) -> DestinationSettingsView: ...

    async def set_langfuse(
        self,
        *,
        enabled: bool | None = None,
        host: str | None = None,
        public_key: str | None = None,
        secret_key: str | None = None,
        actor: str,
        version: int,
    ) -> DestinationSettingsView: ...

    async def set_capture(self, *, enabled: bool, actor: str, version: int) -> DestinationSettingsView: ...

    async def test_langfuse(
        self, *, host: str | None = None, public_key: str | None = None, secret_key: str | None = None
    ) -> ConnectionCheck: ...

    def health(self) -> tuple[DestinationHealth, ...]: ...


# ---------------------------------------------------------------------------------------------------------------------
# Incremento 9.6 (ADR-056; research R44 a R51): impacto ambiental estimado pelo EcoLogits
# ---------------------------------------------------------------------------------------------------------------------

type ImpactGrain = Literal["day", "week", "month", "quarter", "semester"]
type ImpactMatch = Literal["exact", "approximate"]

IMPACT_GRAINS: Final[tuple[ImpactGrain, ...]] = ("day", "week", "month", "quarter", "semester")
DEFAULT_TREE_KG_CO2E: Final = 140.0
"""CO₂e que uma árvore da Mata Atlântica fixa em 20 anos (Revista DAE, Programa Plante Árvore; ADR-056, item 5)."""
TREE_YEARS: Final = 20


@dataclass(frozen=True, slots=True, kw_only=True)
class ImpactQuery:
    """Período em dias locais (inclusivos) no fuso `tz`, em baldes do grão, agrupado por modelo ou Assistant."""

    start: date
    end: date
    tz: str = "UTC"
    grain: ImpactGrain = "day"
    by: UsageGrouping = "model"
    origin: UsageOrigin = "production"

    def __post_init__(self) -> None:
        if self.start > self.end:
            raise InvalidQuery("o início do período é depois do fim", field="start")
        if self.grain not in IMPACT_GRAINS:
            raise InvalidQuery(f"grão desconhecido: {self.grain!r}", field="grain")
        if self.grain == "day" and self.days > MAX_REPORT_DAYS:
            raise InvalidQuery(f"por dia, o período vai até {MAX_REPORT_DAYS} dias", field="grain")
        if self.by not in ("model", "assistant"):
            raise InvalidQuery(f"agrupamento desconhecido: {self.by!r}", field="by")
        if self.origin not in ("production", "evaluation", "all"):
            raise InvalidQuery(f"origem desconhecida: {self.origin!r}", field="origin")
        if not self.tz.strip():
            raise InvalidQuery("fuso vazio", field="tz")

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1


@dataclass(frozen=True, slots=True)
class ImpactMetric:
    """Uma grandeza com a faixa do EcoLogits; o valor exibido é a média dos extremos."""

    min: float = 0.0
    max: float = 0.0

    @property
    def mean(self) -> float:
        return (self.min + self.max) / 2


@dataclass(frozen=True, slots=True, kw_only=True)
class ImpactMetrics:
    """Energia (kWh), aquecimento global (kgCO₂eq), recursos abióticos (kgSbeq), energia primária (MJ) e água (L); e
    GWP, ADPe e PE por fase — a fabricação só existe para essas três."""

    energy_kwh: ImpactMetric = ImpactMetric()
    gwp_kgco2eq: ImpactMetric = ImpactMetric()
    adpe_kgsbeq: ImpactMetric = ImpactMetric()
    pe_mj: ImpactMetric = ImpactMetric()
    wcf_l: ImpactMetric = ImpactMetric()
    gwp_usage: ImpactMetric = ImpactMetric()
    gwp_embodied: ImpactMetric = ImpactMetric()
    adpe_usage: ImpactMetric = ImpactMetric()
    adpe_embodied: ImpactMetric = ImpactMetric()
    pe_usage: ImpactMetric = ImpactMetric()
    pe_embodied: ImpactMetric = ImpactMetric()


@dataclass(frozen=True, slots=True, kw_only=True)
class ImpactCoverage:
    """Elegível = sem falha e com tokens de saída; estimada = elegível com estimativa (exata ou aproximada)."""

    calls: int = 0
    eligible: int = 0
    estimated: int = 0
    approximate: int = 0

    @property
    def unestimated(self) -> int:
        return self.eligible - self.estimated

    @property
    def fraction(self) -> float:
        return 1.0 if self.eligible == 0 else self.estimated / self.eligible


@dataclass(frozen=True, slots=True, kw_only=True)
class ImpactRow:
    """Impacto de uma chave (`provider/model` ou Assistant; `None` = fora de Assistant) num balde ou no período."""

    key: str | None
    impact_model: str | None = None
    """O modelo do EcoLogits da chamada estimada mais recente da chave (`provedor/nome`)."""
    match: ImpactMatch | None = None
    calls: int = 0
    responses: int = 0
    estimated_responses: int = 0
    estimated_output_tokens: int = 0
    coverage: ImpactCoverage = ImpactCoverage()
    metrics: ImpactMetrics = ImpactMetrics()


@dataclass(frozen=True, slots=True, kw_only=True)
class ImpactBucket:
    start: date
    end: date
    """Inclusivos e recortados ao período: o primeiro e o último balde podem ser parciais."""
    calls: int = 0
    responses: int = 0
    estimated_responses: int = 0
    metrics: ImpactMetrics = ImpactMetrics()
    rows: tuple[ImpactRow, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class ImpactTotals:
    metrics: ImpactMetrics = ImpactMetrics()
    coverage: ImpactCoverage = ImpactCoverage()
    responses: int = 0
    estimated_responses: int = 0
    estimated_output_tokens: int = 0
    trees: float = 0.0
    """Árvores para compensar: GWP médio (kg) ÷ fator da instalação."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ImpactReport:
    query: ImpactQuery
    enabled: bool = True
    version: str | None = None
    """Versão do EcoLogits do processo (as linhas antigas podem ter sido estimadas por outra)."""
    tree_kg_co2e: float = DEFAULT_TREE_KG_CO2E
    tree_years: int = TREE_YEARS
    buckets: tuple[ImpactBucket, ...] = ()
    rows: tuple[ImpactRow, ...] = ()
    totals: ImpactTotals | None = None
    previous: ImpactTotals | None = None
    """O período de mesmo tamanho imediatamente antes, para a comparação."""
    clipped_start: date | None = None
    """Primeiro dia que a retenção ainda guarda, quando o período pedido começa antes dele."""


@dataclass(frozen=True, slots=True, kw_only=True)
class BackfillResult:
    estimated: int = 0
    unmatched: int = 0
    failed: int = 0


class ImpactReportSeam(Protocol):
    """Relatório de impacto ambiental — consumido pela 008 (superfície de administração)."""

    async def report(self, query: ImpactQuery) -> ImpactReport: ...
