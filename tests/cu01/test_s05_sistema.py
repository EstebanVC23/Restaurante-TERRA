"""
Suite de Pruebas de Sistema — Sesión 05 (CU01-TERRA).
Casos congelados: CP5.1 y CP5.2.
Ejecución E2E a través de los controladores y entidades reales de dominio,
aislando únicamente la interfaz externa ServicioCorreo.
"""

from datetime import datetime

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva


def test_cp5_1_flujo_e2e_grupo_grande_reconciliacion_correo_lento_y_cupo_original(
    correo_lento,
) -> None:
    """
    CP5.1 (RF03, RF04, RF06, RF09, RF10, RF14, RNF05):
    Flujo extremo a extremo con tropiezos reales en recepción:
    grupo grande (6 personas), búsqueda por nombre, inasistencia al minuto +21,
    reconciliación en ventana con ServicioCorreoLento, rechazo de ajuste de
    capacidad sin mesas extra manteniendo cupo original y auditoría íntegra.
    """
    # 1. Preparación
    politica = PoliticaDeReserva()
    mesa_grupo = Mesa(
        numero_mesa=1,
        capacidad_minima=1,
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(nombre="Salón Principal", mesas=[mesa_grupo])
    cliente = Cliente(
        id_cliente="CLI-S05-1",
        nombre_completo="Valentina Rojas",
        telefono="3105550199",
        correo_electronico="valentina.rojas@ejemplo.com",
    )

    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_lento)

    ahora_creacion = datetime(2026, 12, 2, 18, 0)
    fecha_reserva = datetime(2026, 12, 2, 20, 0)
    ahora_inasistencia = datetime(2026, 12, 2, 20, 21)     # +21 min (supera tolerancia de 20 min)
    ahora_reconciliacion = datetime(2026, 12, 2, 20, 32)   # +12 min pos-vencimiento (<= 15 min)

    reserva = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa_grupo,
        fecha_hora=fecha_reserva,
        personas=6,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    recepcion_ctrl = RecepcionController(
        politica=politica,
        servicio_correo=correo_lento,
        reservas=[reserva],
    )

    # 2. Llamada
    reserva_encontrada = recepcion_ctrl.buscar_reserva("Valentina Rojas")
    resultado_check_in = recepcion_ctrl.procesar_check_in(
        reserva=reserva_encontrada,
        ahora=ahora_inasistencia,
    )
    estado_tras_inasistencia = reserva_encontrada.estado
    strikes_tras_inasistencia = cliente.contar_strikes_activos(ahora_inasistencia)
    mesa_libre_tras_inasistencia = area.buscar_mesa_adecuada(fecha_reserva, 6) is mesa_grupo

    resultado_reconciliacion = recepcion_ctrl.reconciliar_asistencia(
        reserva=reserva_encontrada,
        motivo_demora="Lluvia fuerte y cierre vial",
        ahora=ahora_reconciliacion,
    )
    resultado_ajuste = recepcion_ctrl.ajustar_capacidad(
        reserva=reserva_encontrada,
        area=area,
        personas_extra=2,
    )

    # 3. Aserción
    assert reserva_encontrada is reserva
    assert resultado_check_in is False
    assert estado_tras_inasistencia == EstadoReserva.CANCELADA_INASISTENCIA
    assert strikes_tras_inasistencia == 1
    assert mesa_libre_tras_inasistencia is True

    assert resultado_reconciliacion is True
    assert reserva.estado == EstadoReserva.RECONCILIADA
    assert cliente.contar_strikes_activos(ahora_reconciliacion) == 0
    assert area.buscar_mesa_adecuada(fecha_reserva, 6) is None

    assert resultado_ajuste is False
    assert reserva.cantidad_personas == 6
    assert reserva.estado == EstadoReserva.RECONCILIADA
    assert len(reserva.auditorias) >= 3


def test_cp5_2_flujo_e2e_multiples_reservas_check_in_estandar_y_cancelacion_admin(
    correo_exitoso,
) -> None:
    """
    CP5.2 (RF03, RF06, RF09, RF11):
    Operación concurrente en recepción de dos reservas reales en la misma AreaFisica:
    (a) búsqueda por UUID y check-in estándar exitoso dentro de 15 min, y
    (b) búsqueda por teléfono y cancelación administrativa sin strike liberando mesa.
    """
    # 1. Preparación
    politica = PoliticaDeReserva()
    mesa_1 = Mesa(
        numero_mesa=1,
        capacidad_minima=1,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    mesa_2 = Mesa(
        numero_mesa=2,
        capacidad_minima=1,
        capacidad_maxima=2,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(nombre="Terraza", mesas=[mesa_1, mesa_2])

    cliente_a = Cliente(
        id_cliente="CLI-S05-2A",
        nombre_completo="Carlos Méndez",
        telefono="3114440101",
        correo_electronico="carlos.mendez@ejemplo.com",
    )
    cliente_b = Cliente(
        id_cliente="CLI-S05-2B",
        nombre_completo="Laura Gómez",
        telefono="3125550202",
        correo_electronico="laura.gomez@ejemplo.com",
    )

    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)

    ahora_creacion = datetime(2026, 12, 2, 17, 0)
    fecha_reserva = datetime(2026, 12, 2, 19, 0)
    ahora_check_in_a = datetime(2026, 12, 2, 19, 14)       # +14 min (dentro de tolerancia estándar)
    ahora_cancelacion_b = datetime(2026, 12, 2, 19, 5)

    reserva_a = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_a,
        mesa=mesa_1,
        fecha_hora=fecha_reserva,
        personas=4,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    reserva_b = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_b,
        mesa=mesa_2,
        fecha_hora=fecha_reserva,
        personas=2,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    recepcion_ctrl = RecepcionController(
        politica=politica,
        servicio_correo=correo_exitoso,
        reservas=[reserva_a, reserva_b],
    )
    auditorias_previas_a = len(reserva_a.auditorias)
    auditorias_previas_b = len(reserva_b.auditorias)

    # 2. Llamada
    encontrada_a = recepcion_ctrl.buscar_reserva(reserva_a.uuid)
    resultado_check_in_a = recepcion_ctrl.procesar_check_in(
        reserva=encontrada_a,
        ahora=ahora_check_in_a,
    )

    encontrada_b = recepcion_ctrl.buscar_reserva(cliente_b.telefono)
    recepcion_ctrl.cancelar_admin(
        reserva=encontrada_b,
        motivo="Cancelación solicitada en recepción",
        ahora=ahora_cancelacion_b,
    )

    # 3. Aserción
    assert encontrada_a is reserva_a
    assert resultado_check_in_a is True
    assert reserva_a.estado == EstadoReserva.CUMPLIDA
    assert cliente_a.contar_strikes_activos(ahora_check_in_a) == 0
    assert len(reserva_a.auditorias) == auditorias_previas_a + 1

    assert encontrada_b is reserva_b
    assert reserva_b.estado == EstadoReserva.CANCELADA_ADMIN
    assert cliente_b.contar_strikes_activos(ahora_cancelacion_b) == 0
    assert len(cliente_b.strikes) == 0
    assert area.buscar_mesa_adecuada(fecha_reserva, 2) is mesa_2
    assert len(reserva_b.auditorias) == auditorias_previas_b + 1