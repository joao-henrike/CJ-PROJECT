"""Ponto de entrada comum: configura logs, carrega a configuração e sobe o Uvicorn."""

from collections.abc import Callable
from typing import TypeVar

import uvicorn
from fastapi import FastAPI

from aurora_common.jsonlog import configure_logging
from aurora_common.settings import ServiceSettings, load_settings

SettingsT = TypeVar("SettingsT", bound=ServiceSettings)


def serve(
    service: str,
    settings_cls: type[SettingsT],
    app_factory: Callable[[SettingsT], FastAPI],
) -> None:
    """Sobe o serviço com 1 worker (a escala é por réplica de contêiner, como no Node)."""
    configure_logging(service)
    settings = load_settings(settings_cls)
    configure_logging(service, settings.log_level)
    uvicorn.run(
        app_factory(settings),
        host="0.0.0.0",  # noqa: S104 - o contêiner precisa escutar em todas as interfaces
        port=settings.port,
        log_config=None,  # logs já configurados em JSON acima
        log_level="warning",
        access_log=False,  # o Node não registrava acesso; métricas cobrem o tráfego
        server_header=False,
    )
