"""Serviços da API: liga a requisição HTTP ao motor (005) e às conversas, e devolve respostas no formato OpenAI.

Não conhece HTTP — nem status, nem cabeçalho, nem conexão. Isso é do adapter; aqui existem a resolução do grant (003),
o fluxo de conversa (research R21), a execução e a construção das respostas por `domain/`.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Final

from axon_ai.assistants.api import SUBJECT_PATTERN, GrantResolver, NotFound, Principal, RequestRejected
from axon_ai.graph.api import (
    ExecutionEngine,
    ExecutionGrant,
    ExecutionIssue,
    ExecutionRequest,
    FinalEvent,
    ProgressEvent,
    StepFinished,
    TokenEvent,
)
from axon_ai.http.api import ConversationErasureReport
from axon_ai.http.domain.admission import AdmissionLimits, decide, retry_after
from axon_ai.http.domain.charts import ChartScripts, embeds_event
from axon_ai.http.domain.chat_request import ChatRequest
from axon_ai.http.domain.conversations import exchange, execution_messages, last_assistant, last_user_message
from axon_ai.http.domain.errors import (
    NOT_FOUND,
    QUEUE_TIMEOUT_KIND,
    QUEUE_TIMEOUT_STAGE,
    ConversationMismatch,
    Overloaded,
)
from axon_ai.http.domain.images import VisionUnsupported
from axon_ai.http.domain.openai_chunks import (
    answer_tail,
    completion,
    embeds_chunk,
    final_chunk,
    finish_reason,
    opening_chunk,
    progress_chunk,
    progress_of,
    queue_chunk,
    queue_progress,
    source_chunk,
    status_chunk,
    token_chunk,
)
from axon_ai.http.domain.sources import source_events
from axon_ai.http.domain.timeline import Timeline
from axon_ai.http.ports import Clock, Conversation, ConversationPage, ConversationStore, RequestIds, StoredMessage
from axon_ai.observability.api import RequestUsage, RequestUsageSeam
from axon_ai_contracts import Attachment, Message

FINISH_ERROR: Final = "error"
CONVERSATION_PREFIX: Final = "conv_"
DEFAULT_RETENTION: Final = timedelta(days=180)
"""Prazo de retenção de conversas sem atividade (FR-019); configurável pelo operador (011)."""

logger: Final = logging.getLogger("axon_ai.http")


@dataclass(frozen=True, slots=True, kw_only=True)
class CompletionResult:
    """Resposta sem streaming, com o desfecho separado para o adapter escolher o status."""

    body: dict[str, Any]
    request_id: str
    conversation_id: str | None
    """`None` no pedido efêmero (FR-023)."""
    failed: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class _Prepared:
    """O pedido depois das recusas da conversa e do grant, antes da admissão e de criar qualquer conversa."""

    grant: ExecutionGrant
    existing: Conversation | None
    messages: tuple[Message, ...]
    user: Message


@dataclass(frozen=True, slots=True, kw_only=True)
class _Turn:
    grant: ExecutionGrant
    conversation: Conversation | None
    """`None` no pedido efêmero (FR-023): nada a criar, gravar ou devolver."""
    messages: tuple[Message, ...]
    user: Message
    new: bool

    @property
    def conversation_id(self) -> str | None:
        return None if self.conversation is None else self.conversation.id


class Admission:
    """O lugar de um pedido na admissão: segurando uma vaga, ou esperando na fila (`position` a partir de 1)."""

    __slots__ = ("holding", "position", "released", "waiter")

    def __init__(self, *, waiter: asyncio.Future[None] | None = None, position: int = 0) -> None:
        self.waiter = waiter
        self.position = position
        self.holding = waiter is None
        self.released = False

    @property
    def queued(self) -> bool:
        return not self.holding


class ExecutionSlots:
    """Vagas de execução e a fila de espera, em memória e por processo (FR-016; design.md "Admissão e fila").

    A decisão é a pura de `domain/admission.py`; aqui só se guarda o estado. A vaga liberada passa direto ao primeiro da
    fila — a contagem de vagas ocupadas não cai —, e quem desiste ou esgota a espera sai da fila sem ocupar vaga.
    """

    def __init__(self, limits: AdmissionLimits) -> None:
        self.limits = limits
        self._running = 0
        self._queue: deque[asyncio.Future[None]] = deque()

    def admit(self) -> Admission:
        match decide(self._running, len(self._queue), self.limits):
            case "run":
                self._running += 1
                return Admission()
            case "queue":
                waiter: asyncio.Future[None] = asyncio.get_running_loop().create_future()
                self._queue.append(waiter)
                return Admission(waiter=waiter, position=len(self._queue))
            case _:
                raise Overloaded(retry_after(self.limits))

    async def wait(self, admission: Admission) -> bool:
        """Espera a vaga até o máximo do operador. Falso quando a espera esgota (e o pedido sai da fila)."""
        waiter = admission.waiter
        if admission.holding or waiter is None:
            return True
        await asyncio.wait({waiter}, timeout=self.limits.max_wait.total_seconds())
        if waiter.done() and not waiter.cancelled():
            admission.holding = True
            return True
        self._forget(waiter)
        return False

    def release(self, admission: Admission) -> None:
        """Libera o que o pedido tem — a vaga, ou o lugar na fila. Idempotente; chamado no `finally` da execução."""
        if admission.released:
            return
        admission.released = True
        waiter = admission.waiter
        if admission.holding or (waiter is not None and waiter.done() and not waiter.cancelled()):
            self._hand_over()
        elif waiter is not None:
            self._forget(waiter)

    def _hand_over(self) -> None:
        while self._queue:
            waiter = self._queue.popleft()
            if not waiter.done():
                waiter.set_result(None)
                return
        self._running -= 1

    def _forget(self, waiter: asyncio.Future[None]) -> None:
        if waiter in self._queue:
            self._queue.remove(waiter)
        if not waiter.done():
            waiter.cancel()


class ChatService:
    """Um serviço por processo, montado pela composition root (spec 011)."""

    def __init__(
        self,
        *,
        engine: ExecutionEngine,
        grants: GrantResolver,
        request_ids: RequestIds,
        clock: Clock,
        conversations: ConversationStore,
        conversation_ids: RequestIds,
        admission: AdmissionLimits | None = None,
        charts: ChartScripts | None = None,
        usage: RequestUsageSeam | None = None,
    ) -> None:
        self._engine = engine
        self._usage = usage
        self._charts = charts
        self._grants = grants
        self._request_ids = request_ids
        self._clock = clock
        self._conversations = conversations
        self._conversation_ids = conversation_ids
        self._slots = ExecutionSlots(admission) if admission is not None else None

    async def stream(self, request: ChatRequest, principal: Principal) -> AsyncIterator[dict[str, Any]]:
        """Chunks prontos, um por evento do motor, entregues no instante em que chegam.

        A recusa por sobrecarga sai antes do primeiro chunk — o adapter ainda escolhe o status (503). Quem espera na
        fila recebe a abertura e o aviso de fila na hora; esgotada a espera, o stream termina com o registro de erro
        (FR-017). O progresso vai como raciocínio só até o primeiro token (FR-005, R34) ou, no modo `status`, como
        timeline do Open WebUI do começo ao fim, com o desfecho de cada etapa e o tempo medido aqui (FR-005a, R42).
        """
        prepared = await self._prepare(request, principal)
        admission = self._slots.admit() if self._slots is not None else None
        try:
            turn = await self._start(prepared, request, principal)
            request_id = self._request_ids.next()
            created = self._clock.now()
            model = request.model
            envelope: dict[str, Any] = {"request_id": request_id, "model": model, "created": created}

            events = self._engine.run(turn.grant, self._execution_request(turn, request, request_id))
            timeline = Timeline(created) if request.progress == "status" else None
            yield opening_chunk(**envelope, conversation_id=turn.conversation_id)
            if admission is not None and admission.queued:
                position = admission.position
                if timeline is None:
                    yield queue_chunk(position=position, **envelope)
                else:
                    yield status_chunk(timeline.queued(position), **envelope, progress=queue_progress(position))
                assert self._slots is not None
                if not await self._slots.wait(admission):
                    await _close(events)
                    await self._discard(turn)
                    timed_out = FinalEvent(answer="", errors=(_queue_timeout(),))
                    if timeline is not None:
                        for status in timeline.final(timed_out, self._clock.now()):
                            yield status_chunk(status, **envelope)
                    yield final_chunk(timed_out, **envelope)
                    return
            reasoning = True
            async for event in events:
                match event:
                    case TokenEvent():
                        reasoning = False
                        yield token_chunk(event, **envelope)
                    case ProgressEvent() if timeline is not None:
                        started = timeline.started(event, self._clock.now())
                        yield status_chunk(started, **envelope, progress=progress_of(event))
                    case ProgressEvent():
                        yield progress_chunk(event, **envelope, reasoning=reasoning)
                    case StepFinished() if timeline is not None:
                        for status in timeline.finished(event, self._clock.now()):
                            yield status_chunk(status, **envelope)
                    case FinalEvent():
                        # A tabela dos gráficos e as imagens das tools ficaram retidas: saem depois do último token
                        # (ADR-044, item 9; ADR-052, item 5).
                        tail = answer_tail(event)
                        if tail:
                            yield token_chunk(TokenEvent(text=tail), **envelope)
                        if event.charts and request.charts == "embeds" and self._charts is not None:
                            # Um evento só, com todos: no Open WebUI, cada `embeds` substitui a lista (ADR-052).
                            yield embeds_chunk(embeds_event(event.charts, self._charts), **envelope)
                        if request.citations == "sources":
                            for source in source_events(event.citations):
                                yield source_chunk(source, **envelope)
                        # Grava antes do último chunk: quando o cliente vê o fim, a troca já está no histórico.
                        await self._record(turn, event, request_id)
                        if timeline is not None:
                            for status in timeline.final(event, self._clock.now()):
                                yield status_chunk(status, **envelope)
                        yield final_chunk(event, **envelope, usage=await self._take_usage(request_id))
        finally:
            if admission is not None and self._slots is not None:
                self._slots.release(admission)

    async def complete(self, request: ChatRequest, principal: Principal) -> CompletionResult:
        """Resposta única. O desfecho volta separado porque uma execução que falhou não é 200 (princípio VII)."""
        prepared = await self._prepare(request, principal)
        admission = self._slots.admit() if self._slots is not None else None
        try:
            if admission is not None and self._slots is not None and not await self._slots.wait(admission):
                raise Overloaded(retry_after(self._slots.limits))
            turn = await self._start(prepared, request, principal)
            request_id = self._request_ids.next()
            created = self._clock.now()

            final: FinalEvent | None = None
            async for event in self._engine.run(turn.grant, self._execution_request(turn, request, request_id)):
                if isinstance(event, FinalEvent):
                    final = event
        finally:
            if admission is not None and self._slots is not None:
                self._slots.release(admission)
        if final is None:  # pragma: no cover — o motor promete um evento final sempre
            final = FinalEvent(answer="")
        await self._record(turn, final, request_id)

        return CompletionResult(
            body=completion(
                final,
                request_id=request_id,
                model=request.model,
                created=created,
                conversation_id=turn.conversation_id,
                usage=await self._take_usage(request_id),
            ),
            request_id=request_id,
            conversation_id=turn.conversation_id,
            failed=finish_reason(final) == FINISH_ERROR,
        )

    async def _take_usage(self, request_id: str) -> RequestUsage | None:
        """O uso da resposta (ADR-067). Uma falha aqui nunca derruba a resposta: ela sai sem `usage`."""
        if self._usage is None:
            return None
        try:
            return await self._usage.take(request_id)
        except Exception as error:
            logger.warning("uso da requisição %s indisponível (%s)", request_id, type(error).__name__)
            return None

    async def _prepare(self, request: ChatRequest, principal: Principal) -> _Prepared:
        """Conversa antes do grant: conversa alheia (404) e de outro Assistant (400) são recusadas sem consumir a cota
        do Assistant. Nada é criado aqui: a admissão vem depois, e a recusa por sobrecarga não deixa conversa vazia."""
        user = last_user_message(request.messages)
        requested_assistant = request.model.partition("/")[0]
        existing: Conversation | None = None
        if request.conversation_id is not None:
            existing = await self._conversations.get(principal.subject, request.conversation_id)
            if existing is None:
                raise NotFound(NOT_FOUND)
            if existing.assistant != requested_assistant:
                raise ConversationMismatch(
                    f"a conversa '{existing.id}' é do Assistant '{existing.assistant}', não de '{requested_assistant}'"
                )

        grant = await self._grants.resolve(model=request.model, principal=principal)
        if user.get("attachments") and "generation" not in grant.models.vision:
            # Antes de qualquer custo: o usuário fica sabendo que mandou a imagem ao lugar errado (ADR-044, item 5).
            raise VisionUnsupported(grant.assistant)

        if existing is not None:
            history = await self._conversations.messages(principal.subject, existing.id) or ()
            candidates = await self._candidates(principal.subject, existing.id, history)
            return _Prepared(
                grant=grant,
                existing=existing,
                messages=execution_messages(history, request.messages, candidates),
                user=user,
            )
        return _Prepared(grant=grant, existing=None, messages=tuple(request.messages), user=user)

    async def _candidates(self, owner: str, conversation_id: str, history: Sequence[StoredMessage]) -> list[Attachment]:
        """As imagens da última resposta da conversa, lidas do banco: as candidatas do turno (ADR-044, item 9)."""
        last = last_assistant(history)
        found: list[Attachment] = []
        for meta in last.attachments if last is not None else ():
            image = await self._conversations.attachment(owner, conversation_id, meta.id)
            if image is not None:
                found.append(image)
        return found

    async def _start(self, prepared: _Prepared, request: ChatRequest, principal: Principal) -> _Turn:
        """Admitido (ou na fila, em streaming): sem id, a conversa nasce agora, para que o id saia no primeiro chunk
        (R21) — exceto no pedido efêmero, que não tem conversa (FR-023)."""
        if prepared.existing is None and not request.store:
            return _Turn(
                grant=prepared.grant, conversation=None, messages=prepared.messages, user=prepared.user, new=False
            )
        if prepared.existing is not None:
            return _Turn(
                grant=prepared.grant,
                conversation=prepared.existing,
                messages=prepared.messages,
                user=prepared.user,
                new=False,
            )
        now = self._clock.now()
        conversation = Conversation(
            id=f"{CONVERSATION_PREFIX}{self._conversation_ids.next()}",
            owner=principal.subject,
            assistant=prepared.grant.assistant,
            model=request.model,
            created_at=now,
            last_activity_at=now,
        )
        await self._conversations.create(conversation)
        return _Turn(
            grant=prepared.grant, conversation=conversation, messages=prepared.messages, user=prepared.user, new=True
        )

    async def _discard(self, turn: _Turn) -> None:
        """A espera esgotou com o stream aberto: a conversa que nasceu para este pedido sai, vazia."""
        if turn.new and turn.conversation is not None:
            await self._conversations.delete(turn.conversation.owner, turn.conversation.id)

    async def _record(self, turn: _Turn, final: FinalEvent, request_id: str) -> None:
        """Grava a troca se a execução não falhou. Conversa apagada no meio não recebe a troca (FR-018); o pedido
        efêmero não grava nada (FR-023)."""
        if turn.conversation is None:
            return
        now = self._clock.now()
        records, files = exchange(turn.user, final, request_id=request_id, at=now)
        if records:
            await self._conversations.append(
                turn.conversation.owner, turn.conversation.id, records, at=now, files=files
            )

    @staticmethod
    def _execution_request(turn: _Turn, request: ChatRequest, request_id: str) -> ExecutionRequest:
        """A API **nunca** preenche a data de referência: avaliação fixa a data em processo (FR-012, ADR-013)."""
        return ExecutionRequest(
            request_id=request_id, messages=turn.messages, stream=request.stream, mcp_delegation=request.mcp_delegation
        )


def _queue_timeout() -> ExecutionIssue:
    return ExecutionIssue(
        stage=QUEUE_TIMEOUT_STAGE,
        kind=QUEUE_TIMEOUT_KIND,
        message="a espera por uma vaga de execução esgotou; nenhuma execução aconteceu — tente de novo",
    )


async def _close(events: AsyncIterator[Any]) -> None:
    """Fecha o iterador do motor que nunca chegou a rodar (espera esgotada)."""
    close = getattr(events, "aclose", None)
    if close is not None:
        await close()


class ConversationService:
    """Listar, ler, apagar e expirar conversas — sempre no escopo do subject (clarificação 3)."""

    def __init__(self, *, store: ConversationStore, clock: Clock, retention: timedelta = DEFAULT_RETENTION) -> None:
        self._store = store
        self._clock = clock
        self._retention = retention

    async def page(self, principal: Principal, *, limit: int, cursor: str | None) -> ConversationPage:
        return await self._store.list(principal.subject, limit=limit, cursor=cursor)

    async def read(self, principal: Principal, conversation_id: str) -> tuple[Conversation, Sequence[StoredMessage]]:
        conversation = await self._store.get(principal.subject, conversation_id)
        messages = await self._store.messages(principal.subject, conversation_id)
        if conversation is None or messages is None:
            raise NotFound(NOT_FOUND)
        return conversation, messages

    async def attachment(self, principal: Principal, conversation_id: str, attachment_id: str) -> Attachment:
        """Os bytes de uma imagem da conversa, só para o dono: outro usuário recebe o 404 de sempre (ADR-044)."""
        image = await self._store.attachment(principal.subject, conversation_id, attachment_id)
        if image is None:
            raise NotFound(NOT_FOUND)
        return image

    async def erase_subject(self, subject: str) -> ConversationErasureReport:
        """`ConversationErasure` (incremento 9.7, FR-053; R71)."""
        if not SUBJECT_PATTERN.fullmatch(subject):
            raise RequestRejected(f"subject precisa ser 'user:<id>' ou 'svc:<id>': {subject!r}", field="subject")
        conversations, attachments = await self._store.erase_owner(subject)
        return ConversationErasureReport(conversations=conversations, attachments=attachments)

    async def delete(self, principal: Principal, conversation_id: str) -> None:
        if not await self._store.delete(principal.subject, conversation_id):
            raise NotFound(NOT_FOUND)

    async def expire(self) -> int:
        """Apaga as conversas sem atividade há mais que o prazo (FR-019). Quem agenda é a composition root (011)."""
        return await self._store.delete_inactive(before=self._clock.now() - self._retention)
