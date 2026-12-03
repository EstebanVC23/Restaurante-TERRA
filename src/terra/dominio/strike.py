"""Entidad Strike para control de penalizaciones por inasistencia."""

from datetime import datetime


class Strike:
    """Representa una penalización emitida a un cliente con vigencia temporal."""

    def __init__(
        self,
        id_strike: str,
        fecha_hora: datetime,
        motivo: str,
        vigente: bool = True,
        fecha_vencimiento: datetime | None = None,
    ) -> None:
        self.id_strike = id_strike
        self.fecha_hora = fecha_hora
        self.motivo = motivo
        self.vigente = vigente
        self.fecha_vencimiento = fecha_vencimiento

    def es_vigente(self, ahora: datetime) -> bool:
        """Evalúa si el strike sigue activo y no ha vencido respecto a `ahora`."""
        if not self.vigente:
            return False
        if self.fecha_vencimiento is not None and ahora >= self.fecha_vencimiento:
            return False
        return True

    def anular(self) -> None:
        """Anula administrativamente o por reconciliación el strike."""
        self.vigente = False
