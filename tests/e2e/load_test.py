"""T101 — carga: N atendimentos simultâneos e latência p50/p95 (SC-003, SC-009).

    uv run python tests/e2e/load_test.py --url http://localhost:8000 --concorrencia 20

Usa a OpenAI real (cada atendimento gera 1–3 chamadas ao modelo). Sai com código 1 se
algum atendimento falhar ou se o p95 passar do limite (--p95-max, padrão 30 s).
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import time

import httpx

PERGUNTAS = [
    "Como redefino minha senha do portal?",
    "Os dados dos meus clientes são criptografados?",
    "Quais planos vocês oferecem para o ERP?",
    "Qual o horário de atendimento do suporte técnico?",
    "Como ativo a autenticação em dois fatores?",
    "Quanto custa o CRM por usuário?",
    "O plano Enterprise inclui certificação ISO 27001?",
]


async def _um(client: httpx.AsyncClient, url: str, i: int) -> tuple[float, int, str]:
    pergunta = PERGUNTAS[i % len(PERGUNTAS)]
    started = time.perf_counter()
    try:
        r = await client.post(
            f"{url}/v1/atendimentos", json={"nome": f"Cliente {i}", "pergunta": pergunta}
        )
        status = r.json().get("status", "?") if r.status_code == 200 else f"HTTP {r.status_code}"
        return time.perf_counter() - started, r.status_code, status
    except httpx.HTTPError as exc:
        return time.perf_counter() - started, 0, type(exc).__name__


def _p(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--concorrencia", type=int, default=20)
    parser.add_argument("--p95-max", type=float, default=30.0)
    args = parser.parse_args()

    async with httpx.AsyncClient(timeout=120.0) as client:
        started = time.perf_counter()
        results = await asyncio.gather(
            *(_um(client, args.url, i) for i in range(args.concorrencia))
        )
        total = time.perf_counter() - started

    latencias = [r[0] for r in results]
    erros = [r for r in results if r[1] != 200]
    estados: dict[str, int] = {}
    for _, _, status in results:
        estados[status] = estados.get(status, 0) + 1

    p95 = _p(latencias, 0.95)
    print(f"Atendimentos simultâneos: {args.concorrencia} (tempo total {total:.1f} s)")
    print(
        f"Latência  p50={statistics.median(latencias):.1f} s  p95={p95:.1f} s  "
        f"máx={max(latencias):.1f} s"
    )
    print(f"Resultados: {estados}")
    ok = not erros and p95 <= args.p95_max
    print("OK" if ok else f"FALHOU (erros={len(erros)}, p95 limite={args.p95_max} s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
