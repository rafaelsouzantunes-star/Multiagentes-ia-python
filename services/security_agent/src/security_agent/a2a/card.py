"""Agent Card do Especialista em Segurança (contracts/security-agent.agent-card.json)."""

from __future__ import annotations

from a2a.types import AgentCard

from agents_common.a2a import SkillSpec, build_agent_card

from security_agent.config import AGENT_NAME, VERSION

DESCRIPTION = (
    "Especialista em segurança da informação da empresa. Responde dúvidas sobre a segurança "
    "dos sistemas e softwares da empresa: proteção e privacidade de dados, controle de acesso, "
    "boas práticas, incidentes, phishing e conformidade. Recusa pedidos que facilitem ataques "
    "ou burla de controles."
)

SKILLS = [
    SkillSpec(
        id="protecao-dados",
        name="Proteção e privacidade de dados",
        description=(
            "Explica como os sistemas da empresa protegem dados: criptografia, backups, "
            "retenção, LGPD e privacidade."
        ),
        tags=["criptografia", "lgpd", "privacidade", "backup", "dados"],
        examples=[
            "Os dados dos meus clientes são criptografados?",
            "O sistema está adequado à LGPD?",
        ],
    ),
    SkillSpec(
        id="controle-acesso",
        name="Controle de acesso e autenticação",
        description=(
            "Orienta sobre autenticação, MFA, perfis de permissão, senhas fortes e gestão de "
            "acessos nos sistemas da empresa."
        ),
        tags=["mfa", "senha", "permissões", "autenticação", "sso"],
        examples=[
            "Como ativo a autenticação em dois fatores?",
            "Posso restringir o acesso de um usuário a um módulo?",
        ],
    ),
    SkillSpec(
        id="incidentes-ameacas",
        name="Incidentes e ameaças",
        description=(
            "Orienta usuários diante de suspeitas de incidentes: phishing, vazamento, malware, "
            "acesso indevido, e como reportá-los."
        ),
        tags=["phishing", "incidente", "malware", "vazamento", "golpe"],
        examples=[
            "Recebi um e-mail suspeito em nome da empresa, o que faço?",
            "Acho que minha conta foi acessada por outra pessoa.",
        ],
    ),
    SkillSpec(
        id="conformidade-boas-praticas",
        name="Conformidade e boas práticas",
        description=(
            "Responde sobre políticas de segurança, certificações, auditorias e boas práticas "
            "de uso seguro dos softwares."
        ),
        tags=["iso 27001", "auditoria", "política", "boas práticas"],
        examples=[
            "A empresa possui certificação ISO 27001?",
            "Quais boas práticas devo seguir ao usar o sistema em rede pública?",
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
