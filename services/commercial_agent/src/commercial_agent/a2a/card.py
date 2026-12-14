"""Agent Card do Especialista Comercial (contracts/commercial-agent.agent-card.json)."""

from __future__ import annotations

from a2a.types import AgentCard

from agents_common.a2a import SkillSpec, build_agent_card

from commercial_agent.config import AGENT_NAME, VERSION

DESCRIPTION = (
    "Especialista comercial da empresa. Atende clientes interessados em adquirir ou contratar "
    "os softwares da empresa: produtos, planos, modalidades de contratação, demonstrações, "
    "propostas e próximos passos. Usa exclusivamente o catálogo comercial oficial e nunca "
    "inventa preços."
)

SKILLS = [
    SkillSpec(
        id="catalogo-produtos",
        name="Catálogo de produtos",
        description=(
            "Apresenta os softwares da empresa, seus recursos e para qual público cada um é "
            "indicado."
        ),
        tags=["produtos", "software", "funcionalidades", "erp", "crm"],
        examples=["Quais softwares vocês vendem?", "O ERP de vocês atende indústria?"],
    ),
    SkillSpec(
        id="planos-precos",
        name="Planos e preços",
        description=(
            "Informa planos, modalidades de contratação e preços conforme o catálogo oficial; "
            "quando o preço é sob consulta, orienta a solicitar proposta."
        ),
        tags=["preço", "plano", "assinatura", "licença", "valor"],
        examples=["Quais planos vocês oferecem para o ERP?", "Quanto custa a licença anual?"],
    ),
    SkillSpec(
        id="contratacao-demonstracao",
        name="Contratação, propostas e demonstrações",
        description=(
            "Explica como contratar, solicitar proposta comercial ou agendar demonstração e "
            "informa os canais de contato da equipe comercial."
        ),
        tags=["contratar", "proposta", "demonstração", "orçamento", "vendas"],
        examples=[
            "Como faço para contratar uma demonstração?",
            "Quero um orçamento para 50 usuários.",
        ],
    ),
]


def build_card(base_url: str) -> AgentCard:
    return build_agent_card(
        name=AGENT_NAME,
        description=DESCRIPTION,
        version=VERSION,
        base_url=base_url,
        skills=SKILLS,
    )
