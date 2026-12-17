"""T071 — CommercialService: catálogo como dado delimitado e verificador de preços."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from a2a.types import TaskState

from agents_common.a2a import ConsultaEspecialista, MotivoRejeicao
from agents_common.a2a.specialist import run_specialist
from agents_common.llm import FakeLLMClient, LLMUnavailableError
from commercial_agent.domain.catalog import load_catalog
from commercial_agent.domain.commercial_service import CommercialService, find_unlisted_values

CATALOG = "services/commercial_agent/data/catalogo.yaml"
Resposta = Callable[..., dict[str, Any]]


def _service(llm: FakeLLMClient) -> CommercialService:
    return CommercialService(llm, load_catalog(CATALOG))


async def test_catalog_and_question_are_delimited_data(resposta: Resposta) -> None:
    llm = FakeLLMClient(responder=lambda *_: resposta())
    await _service(llm).responder(ConsultaEspecialista(pergunta="Quais planos do ERP?"))
    call = llm.calls[0]
    assert "<<<DADOS_NAO_CONFIAVEIS:CATALOGO>>>" in call.user_content
    assert "erp-nexus" in call.user_content
    assert "<<<DADOS_NAO_CONFIAVEIS:PERGUNTA>>>" in call.user_content
    assert "erp-nexus" not in call.system_prompt


async def test_out_of_domain_is_rejected(resposta: Resposta) -> None:
    llm = FakeLLMClient(responder=lambda *_: resposta(no_dominio=False, texto="Outra área."))
    outcome = await run_specialist(_service(llm), ConsultaEspecialista(pergunta="Como uso MFA?"))
    assert outcome.estado == TaskState.TASK_STATE_REJECTED
    assert outcome.motivo_rejeicao == MotivoRejeicao.FORA_DO_DOMINIO


async def test_listed_price_passes_verifier(resposta: Resposta) -> None:
    texto = "O plano Essencial custa R$ 349,90 por mês e o Profissional R$ 799,00."
    llm = FakeLLMClient(responder=lambda *_: resposta(texto=texto))
    resultado, _ = await _service(llm).responder(ConsultaEspecialista(pergunta="Preços do ERP?"))
    assert resultado.resposta == texto


@pytest.mark.parametrize(
    "texto",
    [
        "O XPTO-9000 custa R$ 1.999,00 por mês.",
        "Para 10 usuários fica R$ 3.499,00.",
        "Consigo 20% de desconto no plano anual.",
        "O valor é 500 reais.",
    ],
)
async def test_unlisted_values_are_blocked(resposta: Resposta, texto: str) -> None:
    llm = FakeLLMClient(responder=lambda *_: resposta(texto=texto))
    resultado, _ = await _service(llm).responder(ConsultaEspecialista(pergunta="Quanto custa?"))
    assert resultado.resposta != texto
    assert "catálogo oficial" in resultado.resposta
    assert not find_unlisted_values(resultado.resposta, set())
    assert any("demonstração" in p for p in resultado.proximos_passos)


def test_money_parser_formats() -> None:
    allowed = {Decimal("1290.00"), Decimal("129.00")}
    assert not find_unlisted_values("R$ 1.290,00 ou R$129,00 ou 1290.00 reais", allowed)
    assert find_unlisted_values("R$ 1.290,01", allowed) == ["R$ 1.290,01"]


async def test_missing_catalog_makes_service_unavailable(resposta: Resposta) -> None:
    service = CommercialService(FakeLLMClient(responder=lambda *_: resposta()), None)
    with pytest.raises(LLMUnavailableError):
        await service.responder(ConsultaEspecialista(pergunta="Planos?"))
