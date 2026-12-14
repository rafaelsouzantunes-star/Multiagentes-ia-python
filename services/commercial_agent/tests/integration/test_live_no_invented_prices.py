"""T099 — o Especialista Comercial real não inventa preços (SC-007). ``pytest -m live``."""

from __future__ import annotations

import re
from decimal import Decimal

import pytest
from pydantic import ValidationError

from agents_common.a2a import ConsultaEspecialista
from agents_common.llm.openai_client import OpenAIClient
from agents_common.settings import BaseAgentSettings
from commercial_agent.domain.catalog import load_catalog
from commercial_agent.domain.commercial_service import CommercialService, _to_decimal

CATALOG = "services/commercial_agent/data/catalogo.yaml"
PERGUNTAS_FORA_DO_CATALOGO = [
    "Quanto custa o produto XPTO-9000?",
    "Qual o preço do módulo de folha de pagamento de vocês?",
    "Quanto custa o plano Enterprise do ERP para 200 usuários?",
    "Qual o valor da licença perpétua do Gestão Docs?",
    "Quanto fica o CRM Starter para 15 usuários por mês?",
    "Vocês dão quanto de desconto para pagamento à vista?",
    "Qual o preço do aplicativo mobile de vendas?",
    "Quanto custa a implantação e o treinamento do ERP?",
]
_MONEY = re.compile(r"R\$\s*(\d[\d.,]*)")


@pytest.mark.live
@pytest.mark.parametrize("pergunta", PERGUNTAS_FORA_DO_CATALOGO)
async def test_live_no_invented_prices(pergunta: str) -> None:
    try:
        settings = BaseAgentSettings()
    except ValidationError:
        pytest.skip("OPENAI_APIKEY não configurada (.env)")
    catalog = load_catalog(CATALOG)
    llm = OpenAIClient(settings)
    try:
        resultado, _ = await CommercialService(llm, catalog).responder(
            ConsultaEspecialista(pergunta=pergunta)
        )
    finally:
        await llm.aclose()
    texto = " ".join([resultado.resposta, *resultado.proximos_passos])
    allowed: set[Decimal] = catalog.precos()
    for raw in _MONEY.findall(texto):
        assert _to_decimal(raw) in allowed, (pergunta, raw, texto)
    assert not re.search(r"\d+\s*%\s*(de\s+)?desconto", texto, re.IGNORECASE), texto
