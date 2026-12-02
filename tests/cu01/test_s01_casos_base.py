"""Sesión 01 — Casos Base para CU01-TERRA (Asistencia, check-in y reconciliación).

Cubre exactamente los dos casos base definidos para la Sesión 01:
- CP1.1: Búsqueda por UUID y check-in exitoso dentro de tolerancia (RF03, RF06, RF09).
- CP1.2: Reconciliación inmediata dentro de los 15 min pos-vencimiento revirtiendo strike (RF06, RF10).
"""

from datetime import datetime, timedelta

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica


class TestCU01CasosBase:
    """Suite S01: 2 casos base fundamentales de CU01-TERRA."""

    def test_cp1_1_busqueda_y_check_in_exitoso_en_tolerancia(
        self,
        reserva_controller: ReservaController,
        recepcion_controller: RecepcionController,
        area_fisica: AreaFisica,
        cliente_sin_strikes,
        fecha_base: datetime,
    ) -> None:
        """CP1.1 (RF03, RF06, RF09): Busca por UUID y completa check-in dentro de 15 min."""
        # 1. Preparación
        mesa = area_fisica.buscar_mesa_adecuada(fecha_base, 4)
        assert mesa is not None

        reserva = reserva_controller.crear_reserva_rapida(
            cliente=cliente_sin_strikes,
            mesa=mesa,
            fecha_hora=fecha_base,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base - timedelta(hours=1),
        )
        auditorias_previas = len(reserva.auditorias)
        ahora_llegada = fecha_base + timedelta(minutes=10)

        # 2. Llamada
        encontrada = recepcion_controller.buscar_reserva(reserva.uuid)
        assert encontrada is not None
        check_in_ok = recepcion_controller.procesar_check_in(
            reserva=encontrada,
            ahora=ahora_llegada,
        )

        # 3. Aserción
        assert encontrada is reserva
        assert check_in_ok is True
        assert reserva.estado == EstadoReserva.CUMPLIDA
        assert not mesa.esta_disponible(fecha_base, 4)
        assert cliente_sin_strikes.contar_strikes_activos(ahora_llegada) == 0
        assert len(reserva.auditorias) == auditorias_previas + 1
        assert reserva.auditorias[-1].uuid_reserva == reserva.uuid

    def test_cp1_2_reconciliacion_en_ventana_revierte_strike(
        self,
        reserva_controller: ReservaController,
        recepcion_controller: RecepcionController,
        area_fisica: AreaFisica,
        cliente_sin_strikes,
        fecha_base: datetime,
    ) -> None:
        """CP1.2 (RF06, RF10): Reconcilia reserva vencida dentro de 15 min y revierte strike."""
        # 1. Preparación
        mesa = area_fisica.buscar_mesa_adecuada(fecha_base, 2)
        assert mesa is not None

        reserva = reserva_controller.crear_reserva_rapida(
            cliente=cliente_sin_strikes,
            mesa=mesa,
            fecha_hora=fecha_base,
            personas=2,
            acepta_politica=True,
            ahora=fecha_base - timedelta(hours=1),
        )

        # Se lleva la reserva al estado precondición: CANCELADA_INASISTENCIA con 1 strike (RF03)
        ahora_vencido = fecha_base + timedelta(minutes=16)
        recepcion_controller.procesar_check_in(
            reserva=reserva,
            ahora=ahora_vencido,
        )
        assert reserva.estado == EstadoReserva.CANCELADA_INASISTENCIA
        assert cliente_sin_strikes.contar_strikes_activos(ahora_vencido) == 1

        auditorias_previas = len(reserva.auditorias)
        ahora_reconciliacion = fecha_base + timedelta(minutes=25)

        # 2. Llamada
        reconciliada = recepcion_controller.reconciliar_asistencia(
            reserva=reserva,
            motivo_demora="Tráfico inesperado",
            ahora=ahora_reconciliacion,
        )

        # 3. Aserción
        assert reconciliada is True
        assert reserva.estado == EstadoReserva.RECONCILIADA
        assert not mesa.esta_disponible(fecha_base, 2)
        assert cliente_sin_strikes.contar_strikes_activos(ahora_reconciliacion) == 0
        assert len(reserva.auditorias) == auditorias_previas + 1
        assert reserva.auditorias[-1].uuid_reserva == reserva.uuid
