"""Reglas de negocio y políticas operativas de reservas en TERRA."""

from calendar import monthrange
from datetime import datetime, timedelta


def _sumar_meses(fecha: datetime, meses: int) -> datetime:
    """Suma una cantidad exacta de meses calendario preservando la hora."""
    mes_destino = fecha.month - 1 + meses
    anio = fecha.year + mes_destino // 12
    mes = mes_destino % 12 + 1
    dia = min(fecha.day, monthrange(anio, mes)[1])
    return fecha.replace(year=anio, month=mes, day=dia)


class PoliticaDeReserva:
    """Centraliza umbrales de tolerancia, strikes y ventana de reconciliación."""

    TOLERANCIA_ESTANDAR_MIN: int = 15
    TOLERANCIA_GRUPO_GRANDE_MIN: int = 20
    UMBRAL_GRUPO_GRANDE: int = 6
    VENTANA_RECONCILIACION_MIN: int = 15
    LIMITE_STRIKES_ACTIVOS: int = 3
    MESES_VIGENCIA_STRIKE: int = 6

    def obtener_tolerancia(self, cantidad_personas: int) -> int:
        """Retorna 20 min para grupos >= 6 personas y 15 min para grupos estándar (RF04)."""
        if cantidad_personas >= self.UMBRAL_GRUPO_GRANDE:
            return self.TOLERANCIA_GRUPO_GRANDE_MIN
        return self.TOLERANCIA_ESTANDAR_MIN

    def calcular_vencimiento_strike(self, fecha_emision: datetime) -> datetime:
        """Calcula el vencimiento de un strike a 6 meses calendario desde su emisión (RF01)."""
        return _sumar_meses(fecha_emision, self.MESES_VIGENCIA_STRIKE)

    def supera_limite_strikes(self, strikes_activos: int) -> bool:
        """Indica si el cliente alcanzó o superó el límite de 3 strikes activos (RF01)."""
        return strikes_activos >= self.LIMITE_STRIKES_ACTIVOS

    def esta_en_ventana_reconciliacion(
        self,
        fecha_hora_vencimiento: datetime,
        ahora: datetime,
    ) -> bool:
        """Verifica si `ahora` está dentro de los 15 min pos-vencimiento (RF10, RF13)."""
        limite = fecha_hora_vencimiento + timedelta(minutes=self.VENTANA_RECONCILIACION_MIN)
        return fecha_hora_vencimiento <= ahora <= limite
