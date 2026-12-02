"""
Suite de Pruebas de Versión y Prohibición — Sesión 06 (CU01-TERRA).
Casos congelados: CP6.1 y CP6.2.
Validan reglas estrictas de prohibición y criterios de liberación de versión.
"""

from datetime import datetime

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva


def test_cp6_1_version_prohibicion_reconciliacion_expirada_estandar_y_grupo_grande(
    correo_exitoso,
) -> None:
    """
    CP6.1 (RF03, RF04, RF06, RF13):
    Prohibición estricta de reconciliar pasados 15 min pos-vencimiento,
    aplicando de forma idéntica a reservas estándar (< 6 personas) y grupos
    grandes (>= 6 personas), sin revertir strikes, sin reocupar mesas,
    sin disparar correo y sin alterar auditorías.
    """
    # 1. Preparación
    politica = PoliticaDeReserva()
    mesa_estandar = Mesa(
        numero_mesa=1,
        capacidad_minima=1,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    mesa_grupo = Mesa(
        numero_mesa=2,
        capacidad_minima=1,
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(nombre="Salón Interior", mesas=[mesa_estandar, mesa_grupo])

    cliente_estandar = Cliente(
        id_cliente="CLI-S06-1A",
        nombre_completo="Andrés Silva",
        telefono="3150001111",
        correo_electronico="andres.silva@ejemplo.com",
    )
    cliente_grupo = Cliente(
        id_cliente="CLI-S06-1B",
        nombre_completo="Sofía Herrera",
        telefono="3160002222",
        correo_electronico="sofia.herrera@ejemplo.com",
    )

    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)

    ahora_creacion = datetime(2026, 12, 2, 17, 0)
    fecha_reserva = datetime(2026, 12, 2, 19, 0)
    ahora_reconciliacion_estandar = datetime(2026, 12, 2, 19, 31)
    ahora_reconciliacion_grupo = datetime(2026, 12, 2, 19, 36)

    reserva_estandar = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_estandar,
        mesa=mesa_estandar,
        fecha_hora=fecha_reserva,
        personas=4,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    reserva_grupo = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_grupo,
        mesa=mesa_grupo,
        fecha_hora=fecha_reserva,
        personas=6,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    recepcion_ctrl = RecepcionController(
        politica=politica,
        servicio_correo=correo_exitoso,
        reservas=[reserva_estandar, reserva_grupo],
    )

    # Inasistencia en ambas reservas
    recepcion_ctrl.procesar_check_in(reserva_estandar, ahora=datetime(2026, 12, 2, 19, 16))
    recepcion_ctrl.procesar_check_in(reserva_grupo, ahora=datetime(2026, 12, 2, 19, 21))

    auditorias_estandar_previas = len(reserva_estandar.auditorias)
    auditorias_grupo_previas = len(reserva_grupo.auditorias)

    # 2. Llamada (ambas al minuto +16 pos-vencimiento: prohibido por RF13)
    reconciliacion_estandar = recepcion_ctrl.reconciliar_asistencia(
        reserva=reserva_estandar,
        motivo_demora="Tráfico pesado",
        ahora=ahora_reconciliacion_estandar,
    )
    reconciliacion_grupo = recepcion_ctrl.reconciliar_asistencia(
        reserva=reserva_grupo,
        motivo_demora="Demora del transporte grupal",
        ahora=ahora_reconciliacion_grupo,
    )

    # 3. Aserción
    assert reconciliacion_estandar is False
    assert reserva_estandar.estado == EstadoReserva.CANCELADA_INASISTENCIA
    assert cliente_estandar.contar_strikes_activos(ahora_reconciliacion_estandar) == 1
    assert len(reserva_estandar.auditorias) == auditorias_estandar_previas

    assert reconciliacion_grupo is False
    assert reserva_grupo.estado == EstadoReserva.CANCELADA_INASISTENCIA
    assert cliente_grupo.contar_strikes_activos(ahora_reconciliacion_grupo) == 1
    assert len(reserva_grupo.auditorias) == auditorias_grupo_previas

    assert area.buscar_mesa_adecuada(fecha_reserva, 4) is mesa_estandar
    assert area.buscar_mesa_adecuada(fecha_reserva, 6) is mesa_grupo
    assert len(getattr(correo_exitoso, "reconciliaciones_enviadas", [])) == 0


def test_cp6_2_version_prohibicion_strike_cancelacion_admin_e_inalterabilidad_auditoria(
    correo_caido,
) -> None:
    """
    CP6.2 (RF06, RF11, RF14, RNF05):
    Prohibiciones críticas de versión:
    (1) Prohibido generar strike al cancelar administrativamente en recepción
        cuando no hay mesas adicionales para comensales extra (RF11, RF14).
    (2) Prohibido alterar, perder o corromper entradas previas de RegistroAuditoria
        incluso ante falla total de ServicioCorreo (RF06, RNF05).
    """
    # 1. Preparación
    politica = PoliticaDeReserva()
    mesa_1 = Mesa(
        numero_mesa=1,
        capacidad_minima=1,
        capacidad_maxima=2,
        estado_operativo="DISPONIBLE",
    )
    mesa_2 = Mesa(
        numero_mesa=2,
        capacidad_minima=1,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(nombre="Salón Jardín", mesas=[mesa_1, mesa_2])

    cliente_a = Cliente(
        id_cliente="CLI-S06-2A",
        nombre_completo="Martín Duarte",
        telefono="3170003333",
        correo_electronico="martin.duarte@ejemplo.com",
    )
    cliente_b = Cliente(
        id_cliente="CLI-S06-2B",
        nombre_completo="Camila Paredes",
        telefono="3180004444",
        correo_electronico="camila.paredes@ejemplo.com",
    )

    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_caido)

    ahora_creacion = datetime(2026, 12, 2, 17, 0)
    fecha_reserva = datetime(2026, 12, 2, 19, 0)
    ahora_cancelacion_a = datetime(2026, 12, 2, 19, 5)
    ahora_reconciliacion_b = datetime(2026, 12, 2, 19, 25)

    reserva_a = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_a,
        mesa=mesa_1,
        fecha_hora=fecha_reserva,
        personas=2,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    reserva_b = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_b,
        mesa=mesa_2,
        fecha_hora=fecha_reserva,
        personas=4,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    recepcion_ctrl = RecepcionController(
        politica=politica,
        servicio_correo=correo_caido,
        reservas=[reserva_a, reserva_b],
    )

    # Instantánea inmutable previa de auditorías para Flujo A
    instantanea_auditorias_a = list(reserva_a.auditorias)

    # Preparar inasistencia para Flujo B y capturar instantánea previa a reconciliación
    recepcion_ctrl.procesar_check_in(reserva_b, ahora=datetime(2026, 12, 2, 19, 16))
    instantanea_auditorias_b = list(reserva_b.auditorias)

    # 2. Llamada
    # Flujo A: no hay mesas adicionales -> cliente decide cancelar en recepción sin strike
    ajuste_a = recepcion_ctrl.ajustar_capacidad(
        reserva=reserva_a,
        area=area,
        personas_extra=3,
    )
    recepcion_ctrl.cancelar_admin(
        reserva=reserva_a,
        motivo="Sin disponibilidad para comensales adicionales",
        ahora=ahora_cancelacion_a,
    )

    # Flujo B: reconciliación en ventana con ServicioCorreoCaido
    reconciliacion_b = recepcion_ctrl.reconciliar_asistencia(
        reserva=reserva_b,
        motivo_demora="Retraso en parqueadero",
        ahora=ahora_reconciliacion_b,
    )

    # 3. Aserción
    # Flujo A: prohibición de strike + mesa libre + auditoría previa inalterada
    assert ajuste_a is False
    assert reserva_a.estado == EstadoReserva.CANCELADA_ADMIN
    assert len(cliente_a.strikes) == 0
    assert cliente_a.contar_strikes_activos(ahora_cancelacion_a) == 0
    assert area.buscar_mesa_adecuada(fecha_reserva, 2) is mesa_1
    assert reserva_a.auditorias[: len(instantanea_auditorias_a)] == instantanea_auditorias_a
    assert len(reserva_a.auditorias) == len(instantanea_auditorias_a) + 1

    # Flujo B: tolerancia a falla externa + estado íntegro + auditoría previa inalterada
    assert reconciliacion_b is True
    assert reserva_b.estado == EstadoReserva.RECONCILIADA
    assert cliente_b.contar_strikes_activos(ahora_reconciliacion_b) == 0
    assert reserva_b.auditorias[: len(instantanea_auditorias_b)] == instantanea_auditorias_b
    assert len(reserva_b.auditorias) == len(instantanea_auditorias_b) + 1