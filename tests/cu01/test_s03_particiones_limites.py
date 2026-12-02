"""Sesión 03 — Particiones de Equivalencia y Análisis de Valores Límite (CU01-TERRA).

Cubre exactamente los dos casos parametrizados de la Sesión 03:
- CP3.1: Particiones y fronteras de tamaño de grupo y tolerancia en check-in (RF03, RF04).
- CP3.2: Particiones y fronteras de la ventana de reconciliación pos-vencimiento (RF10, RF13).
"""

from datetime import datetime, timedelta

import pytest

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import Mesa
from terra.dominio.politica import PoliticaDeReserva


@pytest.mark.parametrize(
    (
        "cantidad_personas",
        "delta_llegada_min",
        "esperado_ok",
        "estado_esperado",
        "strikes_esperados",
        "mesa_disponible_esperada",
    ),
    [
        # Válido base: grupo estándar (2 personas) con llegada puntual a los 0 min.
        (2, 0, True, EstadoReserva.CUMPLIDA, 0, False),
        # Borde válido estándar: máximo grupo estándar (5 personas) en límite de 15 min.
        (5, 15, True, EstadoReserva.CUMPLIDA, 0, False),
        # Primer valor inválido estándar: 5 personas llegando a los 16 min (> 15 min).
        (5, 16, False, EstadoReserva.CANCELADA_INASISTENCIA, 1, True),
        # Inicio grupo grande: 6 personas llegando a los 16 min (dentro de extensión de 20 min).
        (6, 16, True, EstadoReserva.CUMPLIDA, 0, False),
        # Borde válido grupo grande: 6 personas en el límite exacto de 20 min.
        (6, 20, True, EstadoReserva.CUMPLIDA, 0, False),
        # Primer valor inválido grupo grande: 6 personas llegando a los 21 min (> 20 min).
        (6, 21, False, EstadoReserva.CANCELADA_INASISTENCIA, 1, True),
    ],
)
def test_cp3_1_particiones_y_limites_tolerancia_check_in(
    cantidad_personas: int,
    delta_llegada_min: int,
    esperado_ok: bool,
    estado_esperado: EstadoReserva,
    strikes_esperados: int,
    mesa_disponible_esperada: bool,
    correo_exitoso,
) -> None:
    """CP3.1 (RF03, RF04): Valida particiones y valores límite de tolerancia en check-in."""
    # 1. Preparación
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    recepcion_controller = RecepcionController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    fecha_hora = datetime(2026, 12, 1, 19, 0)
    ahora_creacion = datetime(2026, 12, 1, 17, 0)
    ahora_llegada = fecha_hora + timedelta(minutes=delta_llegada_min)

    mesa = Mesa(
        numero_mesa=1,
        capacidad_minima=1,
        capacidad_maxima=8,
        estado_operativo="DISPONIBLE",
    )
    cliente = Cliente(
        id_cliente="CLI-S03-1",
        nombre_completo="Mariana Silva",
        telefono="3015550101",
        correo_electronico="mariana@terra.co",
    )
    reserva = reserva_controller.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa,
        fecha_hora=fecha_hora,
        personas=cantidad_personas,
        acepta_politica=True,
        ahora=ahora_creacion,
    )

    # 2. Llamada
    check_in_ok = recepcion_controller.procesar_check_in(
        reserva=reserva,
        ahora=ahora_llegada,
    )

    # 3. Aserción
    assert check_in_ok is esperado_ok
    assert reserva.estado == estado_esperado
    assert cliente.contar_strikes_activos(ahora_llegada) == strikes_esperados
    assert mesa.esta_disponible(fecha_hora, cantidad_personas) is mesa_disponible_esperada


@pytest.mark.parametrize(
    (
        "cantidad_personas",
        "tolerancia_min",
        "delta_pos_vencimiento_min",
        "esperado_ok",
        "estado_esperado",
        "strikes_esperados",
        "mesa_disponible_esperada",
    ),
    [
        # Válido interior estándar: 4 personas (tolerancia 15 min) reconciliando a +10 min pos-vencimiento.
        (4, 15, 10, True, EstadoReserva.RECONCILIADA, 0, False),
        # Borde válido estándar: 5 personas (tolerancia 15 min) en límite exacto de +15 min pos-vencimiento.
        (5, 15, 15, True, EstadoReserva.RECONCILIADA, 0, False),
        # Primer valor inválido estándar: 5 personas a +16 min pos-vencimiento (> 15 min).
        (5, 15, 16, False, EstadoReserva.CANCELADA_INASISTENCIA, 1, True),
        # Borde válido grupo grande: 6 personas (tolerancia 20 min) en límite exacto de +15 min pos-vencimiento.
        (6, 20, 15, True, EstadoReserva.RECONCILIADA, 0, False),
        # Primer valor inválido grupo grande: 6 personas a +16 min pos-vencimiento (> 15 min).
        (6, 20, 16, False, EstadoReserva.CANCELADA_INASISTENCIA, 1, True),
    ],
)
def test_cp3_2_particiones_y_limites_ventana_reconciliacion(
    cantidad_personas: int,
    tolerancia_min: int,
    delta_pos_vencimiento_min: int,
    esperado_ok: bool,
    estado_esperado: EstadoReserva,
    strikes_esperados: int,
    mesa_disponible_esperada: bool,
    correo_exitoso,
) -> None:
    """CP3.2 (RF10, RF13): Valida particiones y límites de reconciliación pos-vencimiento."""
    # 1. Preparación
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    recepcion_controller = RecepcionController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    fecha_hora = datetime(2026, 12, 1, 19, 0)
    ahora_creacion = datetime(2026, 12, 1, 17, 0)
    ahora_cancelacion = fecha_hora + timedelta(minutes=tolerancia_min + 1)
    ahora_reconciliacion = fecha_hora + timedelta(
        minutes=tolerancia_min + delta_pos_vencimiento_min
    )

    mesa = Mesa(
        numero_mesa=2,
        capacidad_minima=1,
        capacidad_maxima=8,
        estado_operativo="DISPONIBLE",
    )
    cliente = Cliente(
        id_cliente="CLI-S03-2",
        nombre_completo="Andrés Morales",
        telefono="3015550202",
        correo_electronico="andres@terra.co",
    )
    reserva = reserva_controller.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa,
        fecha_hora=fecha_hora,
        personas=cantidad_personas,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    assert recepcion_controller.procesar_check_in(reserva=reserva, ahora=ahora_cancelacion) is False
    assert reserva.estado == EstadoReserva.CANCELADA_INASISTENCIA
    assert cliente.contar_strikes_activos(ahora_cancelacion) == 1

    # 2. Llamada
    reconciliada = recepcion_controller.reconciliar_asistencia(
        reserva=reserva,
        motivo_demora="Retraso en traslado",
        ahora=ahora_reconciliacion,
    )

    # 3. Aserción
    assert reconciliada is esperado_ok
    assert reserva.estado == estado_esperado
    assert cliente.contar_strikes_activos(ahora_reconciliacion) == strikes_esperados
    assert mesa.esta_disponible(fecha_hora, cantidad_personas) is mesa_disponible_esperada