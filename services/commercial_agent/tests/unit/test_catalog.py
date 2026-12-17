"""T070 — carregador do catálogo comercial."""

from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from commercial_agent.domain.catalog import CatalogError, Modalidade, load_catalog

CATALOG = Path("services/commercial_agent/data/catalogo.yaml")


def _write(tmp_path: Path, data: Any) -> Path:
    path = tmp_path / "catalogo.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def _valid() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(CATALOG.read_text(encoding="utf-8"))
    return data


def test_example_catalog_loads() -> None:
    catalog = load_catalog(CATALOG)
    assert 2 <= len(catalog.produtos) <= 3
    assert catalog.canais
    assert Decimal("349.90") in catalog.precos()


def test_null_price_means_on_request() -> None:
    catalog = load_catalog(CATALOG)
    sob_consulta = [p for prod in catalog.produtos for p in prod.planos if p.preco is None]
    assert sob_consulta
    assert any(p.modalidade == Modalidade.SOB_CONSULTA for p in sob_consulta)
    # Preços nulos não entram na lista de valores que o especialista pode citar.
    assert all(v is not None for v in catalog.precos())


def test_missing_required_field_is_an_error(tmp_path: Path) -> None:
    data = _valid()
    del data["produtos"][0]["nome"]
    with pytest.raises(CatalogError, match="inválido"):
        load_catalog(_write(tmp_path, data))


def test_invalid_modalidade_is_an_error(tmp_path: Path) -> None:
    data = _valid()
    data["produtos"][0]["planos"][0]["modalidade"] = "semanal"
    with pytest.raises(CatalogError):
        load_catalog(_write(tmp_path, data))


def test_missing_file_and_bad_yaml_are_errors(tmp_path: Path) -> None:
    with pytest.raises(CatalogError, match="não encontrado"):
        load_catalog(tmp_path / "nao-existe.yaml")
    bad = tmp_path / "ruim.yaml"
    bad.write_text("produtos: [:\n", encoding="utf-8")
    with pytest.raises(CatalogError):
        load_catalog(bad)


async def test_ready_is_503_with_invalid_catalog(
    tmp_path: Path, make_app: Callable[..., Any]
) -> None:
    data = _valid()
    data["canais"] = []
    app = make_app(catalog_path=str(_write(tmp_path, data)))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        r = await c.get("/ready")
        assert r.status_code == 503
        assert r.json()["checks"]["catalogo"] == "fail"
        assert (await c.get("/health")).status_code == 200
