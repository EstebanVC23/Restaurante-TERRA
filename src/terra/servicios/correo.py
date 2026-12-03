"""Interfaz contractual del servicio externo de correo electrónico."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from terra.dominio.reserva import Reserva


class ServicioCorreo(Protocol):
    """Contrato esperado para adaptadores o dobles del proveedor de correo."""

    def enviar_confirmacion(self, reserva: Reserva) -> bool:
        """Envía correo de confirmación para una reserva confirmada."""
        ...

    def enviar_notificacion_reconciliacion(self, reserva: Reserva) -> bool:
        """Envía notificación de reconciliación aprobada."""
        ...
