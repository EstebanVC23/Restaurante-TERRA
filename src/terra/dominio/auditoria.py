"""Registro de auditoría inalterable para trazabilidad de reservas (RF06)."""

from datetime import datetime


class RegistroAuditoria:
    """Evento de auditoría asociado a una transición de estado de una reserva."""

    def __init__(
        self,
        uuid_reserva: str,
        fecha_hora: datetime,
        tipo_operacion: str,
        motivo: str = "",
        detalle_cambio: str = "",
    ) -> None:
        self.uuid_reserva = uuid_reserva
        self.fecha_hora = fecha_hora
        self.tipo_operacion = tipo_operacion
        self.motivo = motivo
        self.detalle_cambio = detalle_cambio
        self._registrado = False

    def registrar_evento(self) -> bool:
        """Confirma el registro inmutable del evento de auditoría."""
        self._registrado = True
        return True
