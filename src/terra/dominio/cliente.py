"""Entidad Cliente: validación de strikes, reservas paralelas y creación de reservas."""

from __future__ import annotations

from datetime import datetime
import threading
from uuid import uuid4

from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import Mesa
from terra.dominio.politica import PoliticaDeReserva
from terra.dominio.reserva import Reserva
from terra.dominio.strike import Strike


class Cliente:
    """Representa al comensal y centraliza reglas de admisión e historial de strikes."""

    _ESTADOS_ACTIVOS = {
        EstadoReserva.CONFIRMADA,
        EstadoReserva.CUMPLIDA,
        EstadoReserva.RECONCILIADA,
    }

    def __init__(
        self,
        id_cliente: str,
        nombre_completo: str,
        telefono: str,
        correo_electronico: str,
        strikes: list[Strike] | None = None,
        reservas: list[Reserva] | None = None,
    ) -> None:
        self.id_cliente = id_cliente
        self.nombre_completo = nombre_completo
        self.telefono = telefono
        self.correo_electronico = correo_electronico
        self.strikes: list[Strike] = list(strikes) if strikes is not None else []
        self.reservas: list[Reserva] = list(reservas) if reservas is not None else []
        self._lock = threading.RLock()

    def contar_strikes_activos(self, ahora: datetime) -> int:
        """Cuenta los strikes vigentes respecto al instante `ahora` (RF01)."""
        return sum(1 for strike in self.strikes if strike.es_vigente(ahora))

    def puede_reservar(self, politica: PoliticaDeReserva, ahora: datetime) -> bool:
        """Verifica que el cliente no supere el límite permitido de strikes activos (RF01)."""
        return not politica.supera_limite_strikes(self.contar_strikes_activos(ahora))

    def puede_reservar_paralela(
        self,
        fecha_hora: datetime,
        mesa: Mesa,
        ahora: datetime,
    ) -> bool:
        """Permite reserva paralela en la misma franja solo en mesa distinta y con 0 strikes (RF02)."""
        reservas_misma_franja = [
            reserva
            for reserva in self.reservas
            if reserva.estado in self._ESTADOS_ACTIVOS and reserva.fecha_hora == fecha_hora
        ]
        if not reservas_misma_franja:
            return True
        if any(reserva.mesa is mesa or reserva.mesa.numero_mesa == mesa.numero_mesa for reserva in reservas_misma_franja):
            return False
        return self.contar_strikes_activos(ahora) == 0

    def asignar_strike(
        self,
        motivo: str,
        politica: PoliticaDeReserva,
        ahora: datetime,
    ) -> Strike:
        """Emite y asocia un nuevo strike con vigencia de 6 meses."""
        strike = Strike(
            id_strike=f"STR-{uuid4().hex[:8].upper()}",
            fecha_hora=ahora,
            motivo=motivo,
            vigente=True,
            fecha_vencimiento=politica.calcular_vencimiento_strike(ahora),
        )
        self.strikes.append(strike)
        return strike

    def crear_reserva(
        self,
        fecha_hora: datetime,
        personas: int,
        mesa: Mesa,
        politica: PoliticaDeReserva,
        acepta_politica: bool,
        ahora: datetime,
    ) -> Reserva:
        """Valida reglas de negocio, reserva atómicamente la mesa y confirma la reserva."""
        with self._lock:
            if not acepta_politica:
                raise ValueError("Debe aceptar explícitamente la política de reservas (RF07)")
            if not self.puede_reservar(politica, ahora):
                raise ValueError("Cliente bloqueado por registrar >= 3 strikes activos (RF01)")
            if not self.puede_reservar_paralela(fecha_hora, mesa, ahora):
                raise ValueError("No se permite reserva paralela con strikes activos o en la misma mesa (RF02)")

            mesa.reservar(fecha_hora, personas)
            try:
                tolerancia = politica.obtener_tolerancia(personas)
                reserva = Reserva(
                    uuid="",
                    fecha_hora=fecha_hora,
                    cantidad_personas=personas,
                    estado=EstadoReserva.BORRADOR,
                    fecha_hora_creacion=ahora,
                    tolerancia_minutos=tolerancia,
                    politica_aceptada=False,
                    mesa=mesa,
                    auditorias=[],
                    cliente=self,
                    politica=politica,
                )
                reserva.confirmar(politica_aceptada=acepta_politica, ahora=ahora)
                self.reservas.append(reserva)
                Reserva.registrar_en_repositorio(reserva)
                return reserva
            except Exception:
                mesa.liberar(fecha_hora)
                raise
