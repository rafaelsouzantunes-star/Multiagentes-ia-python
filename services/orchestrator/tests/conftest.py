"""Fixtures do Orquestrador: settings isoladas, LLM simulado e especialistas em processo."""

from __future__ import annotations

import unicodedata
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any, cast

import httpx
import pytest
from fastapi import FastAPI
from pydantic import BaseModel, ValidationError

from agents_common.a2a import A2A_VERSION, A2A_VERSION_HEADER, ResultadoEspecialista
from agents_common.llm import FakeLLMClient, LLMClient
from agents_common.llm.openai_client import OpenAIClient
from agents_common.settings import BaseAgentSettings
from commercial_agent.config import CommercialAgentSettings
from commercial_agent.main import create_app as create_commercial_app
from orchestrator.config import OrchestratorSettings
from orchestrator.domain.consolidation import RespostaConsolidada
from orchestrator.domain.routing_models import RoutingDecision
from orchestrator.main import create_app as create_orchestrator_app
from security_agent.config import SecurityAgentSettings
from security_agent.main import create_app as create_security_app

SEC_URL = "http://security-agent:8001"
COM_URL = "http://commercial-agent:8002"
SEC_KEY = "sec-key-test"
COM_KEY = "com-key-test"
CATALOG = "services/commercial_agent/data/catalogo.yaml"


def fold(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def question_of(user_content: str) -> str:
    """Extrai a pergunta do bloco delimitado (o que o LLM "vê")."""
    start = user_content.find("<<<DADOS_NAO_CONFIAVEIS:PERGUNTA>>>")
    end = user_content.find("<<<FIM_DADOS_NAO_CONFIAVEIS:PERGUNTA>>>")
    if start == -1 or end == -1:
        return user_content
    return user_content[start + len("<<<DADOS_NAO_CONFIAVEIS:PERGUNTA>>>") : end].strip()


def orchestrator_settings(**overrides: Any) -> OrchestratorSettings:
    data: dict[str, Any] = {
        "OPENAI_APIKEY": "sk-test",
        "specialist_urls": f"{SEC_URL},{COM_URL}",
        "security_agent_api_key": SEC_KEY,
        "commercial_agent_api_key": COM_KEY,
        "a2a_timeout_seconds": 2.0,
        "a2a_max_retries": 1,
        "request_deadline_seconds": 10.0,
    }
    data.update(overrides)
    return OrchestratorSettings(_env_file=None, **data)


# --------------------------------------------------------------------------- LLM simulado
def decision(
    categoria: str,
    especialistas: list[str] | None = None,
    resposta: str | None = None,
    passos: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "categoria": categoria,
        "especialistas": especialistas or [],
        "resposta_direta": resposta,
        "proximos_passos": passos or [],
        "justificativa": "teste",
    }


def default_route(pergunta: str) -> dict[str, Any]:
    """Roteador determinístico por palavras-chave (substitui o LLM nos testes)."""
    q = fold(pergunta)
    sec = any(
        k in q for k in ("cripto", "lgpd", "phishing", "invad", "iso 27001", "mfa", "senha forte")
    )
    com = any(k in q for k in ("plano", "preco", "custa", "orcamento", "contratar", "xpto"))
    if sec and com:
        return decision("multipla", ["security-agent", "commercial-agent"])
    if sec:
        return decision("seguranca_informacao", ["security-agent"])
    if com:
        return decision("comercial", ["commercial-agent"])
    if any(k in q for k in ("bolo", "futebol", "receita")):
        return decision(
            "fora_de_escopo", resposta="Olá! Posso ajudar apenas com assuntos da empresa."
        )
    return decision(
        "suporte_geral",
        resposta="Olá! Para redefinir a senha, use a opção 'Esqueci minha senha' no portal.",
        passos=["Acesse o portal do cliente."],
    )


@dataclass
class RouterLLM:
    """Fake do LLM do Orquestrador: roteamento + consolidação."""

    route: Callable[[str], dict[str, Any] | Exception] = default_route
    consolidation: dict[str, Any] | Exception | None = None
    fake: FakeLLMClient = field(default_factory=FakeLLMClient)

    def __post_init__(self) -> None:
        self.fake.responder = self._respond

    def _respond(
        self, system: str, user: str, model: type[BaseModel]
    ) -> BaseModel | dict[str, Any] | Exception:
        if model is RoutingDecision:
            if "nenhum especialista está disponível" in system:
                # Comporta-se como o modelo real: respeita a ordem de responder diretamente.
                return decision(
                    "suporte_geral",
                    resposta="Olá! Posso orientar você diretamente sobre isso.",
                )
            return self.route(question_of(user))
        if model is RespostaConsolidada:
            return self.consolidation or {
                "resposta": "Resposta consolidada das áreas de segurança e comercial.",
                "proximos_passos": ["Fale com a equipe comercial."],
            }
        raise AssertionError(f"modelo inesperado {model}")


def specialist_answer(pergunta: str) -> dict[str, Any]:
    q = fold(pergunta)
    if "invad" in q:
        return {
            "no_dominio": True,
            "pedido_recusado": True,
            "resposta": "Não posso ajudar com invasão de sistemas.",
            "proximos_passos": ["Se suspeitar de incidente, reporte à equipe de segurança."],
            "confianca": "alta",
        }
    return {
        "no_dominio": True,
        "resposta": "Sim. Os dados são criptografados em trânsito e em repouso.",
        "proximos_passos": ["Consulte a política de segurança no portal do cliente."],
        "confianca": "alta",
    }


def commercial_answer(pergunta: str) -> dict[str, Any]:
    q = fold(pergunta)
    if "xpto" in q:
        return {
            "no_dominio": True,
            "resposta": "Não encontrei o produto XPTO-9000 no catálogo oficial.",
            "proximos_passos": ["Solicite uma proposta pelo e-mail comercial."],
            "confianca": "alta",
        }
    return {
        "no_dominio": True,
        "resposta": (
            "O ERP Nexus tem os planos Essencial (R$ 349,90/mês) e Profissional "
            "(R$ 799,00/mês); o Enterprise é sob consulta."
        ),
        "proximos_passos": ["Agende uma demonstração."],
        "confianca": "alta",
    }


def specialist_llm(answer: Callable[[str], dict[str, Any] | Exception]) -> FakeLLMClient:
    def respond(system: str, user: str, model: type[BaseModel]) -> Any:
        assert model is ResultadoEspecialista
        return answer(question_of(user))

    return FakeLLMClient(responder=respond)


# --------------------------------------------------------------------------- apps
def security_app(llm: FakeLLMClient | None = None) -> FastAPI:
    settings = SecurityAgentSettings(
        _env_file=None, OPENAI_APIKEY="sk-test", A2A_API_KEY=SEC_KEY, PUBLIC_BASE_URL=SEC_URL
    )
    return create_security_app(settings, llm=llm or specialist_llm(specialist_answer))


def commercial_app(llm: FakeLLMClient | None = None, catalog_path: str = CATALOG) -> FastAPI:
    settings = CommercialAgentSettings(
        _env_file=None,
        OPENAI_APIKEY="sk-test",
        A2A_API_KEY=COM_KEY,
        PUBLIC_BASE_URL=COM_URL,
        catalog_path=catalog_path,
    )
    return create_commercial_app(settings, llm=llm or specialist_llm(commercial_answer))


def down_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    return httpx.MockTransport(handler)


@dataclass
class System:
    """Orquestrador + especialistas em processo, ligados por transportes ASGI."""

    app: FastAPI
    client: httpx.AsyncClient
    router_llm: RouterLLM
    specialist_http: httpx.AsyncClient

    async def ask(
        self, pergunta: str, nome: str = "Maria", headers: dict[str, str] | None = None
    ) -> httpx.Response:
        return await self.client.post(
            "/v1/atendimentos", json={"nome": nome, "pergunta": pergunta}, headers=headers
        )


@pytest.fixture
async def build_system() -> AsyncIterator[Callable[..., Any]]:
    created: list[httpx.AsyncClient] = []

    async def _build(
        *,
        security: FastAPI | bool | None = True,
        commercial: FastAPI | bool | None = True,
        router_llm: RouterLLM | None = None,
        discover: bool = True,
        **settings_overrides: Any,
    ) -> System:
        mounts: dict[str, httpx.AsyncBaseTransport] = {}
        for url, value, factory in (
            (SEC_URL, security, security_app),
            (COM_URL, commercial, commercial_app),
        ):
            if value is True:
                mounts[url] = httpx.ASGITransport(app=factory())
            elif isinstance(value, FastAPI):
                mounts[url] = httpx.ASGITransport(app=value)
            else:
                mounts[url] = down_transport()
        specialist_http = httpx.AsyncClient(
            mounts=mounts, headers={A2A_VERSION_HEADER: A2A_VERSION}
        )
        router_llm = router_llm or RouterLLM()
        app = create_orchestrator_app(
            orchestrator_settings(**settings_overrides),
            llm=router_llm.fake,
            http_client=specialist_http,
            start_registry=False,
        )
        if discover:
            await app.state.registry.discover_all()
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://orchestrator",
        )
        created.extend([client, specialist_http])
        return System(
            app=app, client=client, router_llm=router_llm, specialist_http=specialist_http
        )

    yield _build
    for created_client in created:
        await created_client.aclose()


@pytest.fixture
async def system(build_system: Callable[..., Any]) -> System:
    system_: System = await build_system()
    return system_


@dataclass(frozen=True)
class Factories:
    """Fábricas do conftest expostas aos testes (o conftest não é importável)."""

    security_app: Callable[..., FastAPI] = security_app
    commercial_app: Callable[..., FastAPI] = commercial_app
    specialist_llm: Callable[..., FakeLLMClient] = specialist_llm
    specialist_answer: Callable[[str], dict[str, Any]] = specialist_answer
    commercial_answer: Callable[[str], dict[str, Any]] = commercial_answer
    decision: Callable[..., dict[str, Any]] = decision
    default_route: Callable[[str], dict[str, Any]] = default_route
    router_llm: Callable[..., RouterLLM] = RouterLLM


@pytest.fixture
def factories() -> Factories:
    return Factories()


# --------------------------------------------------------------------------- live
class LiveRouter:
    """Usa o cliente real da OpenAI no lugar do ``RouterLLM`` simulado."""

    def __init__(self, llm: LLMClient) -> None:
        self.fake = llm


@pytest.fixture
async def live_system(build_system: Callable[..., Any]) -> AsyncIterator[System]:
    """Os três agentes em processo usando a OpenAI real (testes ``live``)."""
    try:
        base = BaseAgentSettings()
    except ValidationError:
        pytest.skip("OPENAI_APIKEY não configurada (.env)")
    llm = OpenAIClient(base)
    system: System = await build_system(
        security=security_app(cast(FakeLLMClient, llm)),
        commercial=commercial_app(cast(FakeLLMClient, llm)),
        router_llm=cast(RouterLLM, LiveRouter(llm)),
        a2a_timeout_seconds=40.0,
        request_deadline_seconds=90.0,
    )
    yield system
    await llm.aclose()
