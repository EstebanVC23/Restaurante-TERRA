"""Fixtures compartidas y dobles de prueba externos para CU03-TERRA y CU01-TERRA.

REGLA DE ARQUITECTURA:
En pruebas de componentes (S04) y sistema (S05) SOLO se simulan servicios externos
(como ServicioCorreo). Nunca simular clases propias de `terra.dominio` o `terra.controladores`.
"""

from datetime import datetime
import time
import pytest


class ServicioNoDisponible(Exception):
    """Excepción lanzada cuando un colaborador externo no responde."""


class ServicioCorreoExitoso:
    """Doble externo: registra confirmaciones y reconciliaciones enviadas."""

    def __init__(self) -> None:
        self.enviados: list[tuple[str, str]] = []
        self.pendientes: list[str] = []

    def enviar_confirmacion(self, reserva) -> bool:
        self.enviados.append(("confirmacion", getattr(reserva, "uuid", "")))
        return True

    def enviar_notificacion_reconciliacion(self, reserva) -> bool:
        self.enviados.append(("reconciliacion", getattr(reserva, "uuid", "")))
        return True


class ServicioCorreoCaido:
    """Doble externo: simula caída del servidor SMTP (Lineamiento 5 de Sommerville / RNF05)."""

    def enviar_confirmacion(self, reserva) -> bool:
        raise ServicioNoDisponible("Proveedor de correo no disponible")

    def enviar_notificacion_reconciliacion(self, reserva) -> bool:
        raise ServicioNoDisponible("Proveedor de correo no disponible")


class ServicioCorreoLento:
    """Doble externo: simula latencia controlada para pruebas de temporización."""

    def __init__(self, demora_segundos: float = 0.05) -> None:
        self.demora_segundos = demora_segundos
        self.enviados: list[tuple[str, str]] = []

    def enviar_confirmacion(self, reserva) -> bool:
        time.sleep(self.demora_segundos)
        self.enviados.append(("confirmacion", getattr(reserva, "uuid", "")))
        return True

    def enviar_notificacion_reconciliacion(self, reserva) -> bool:
        time.sleep(self.demora_segundos)
        self.enviados.append(("reconciliacion", getattr(reserva, "uuid", "")))
        return True


@pytest.fixture
def fecha_base() -> datetime:
    """Reloj determinista base para inyectar en el parámetro `ahora`."""
    return datetime(2026, 12, 4, 19, 0, 0)


@pytest.fixture
def correo_exitoso() -> ServicioCorreoExitoso:
    return ServicioCorreoExitoso()


@pytest.fixture
def correo_caido() -> ServicioCorreoCaido:
    return ServicioCorreoCaido()


@pytest.fixture
def correo_lento() -> ServicioCorreoLento:
    return ServicioCorreoLento()
