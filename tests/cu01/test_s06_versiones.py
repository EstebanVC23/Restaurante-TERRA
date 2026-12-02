"""
Sesión 06 — Pruebas de versiones (CU01-TERRA).

Valida criterios de entrega de versión:
- Prohibiciones explícitas de requerimientos (RF13 y RF11).
- Escenario creíble de uso real con tropiezos combinando 6 RF + RNF05 (CP6.2).
"""

from datetime import timedelta

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva


def test_cp6_1_prohibicion_estricta_reconciliar_tras_15_min_estandar_y_grupo_grande(
    fecha_base,
    correo_exitoso,
):
    """
    CP6.1 (RF03, RF04, RF13):
    Verifica la prohibición estricta de reconciliar pasados 15 minutos desde la
    cancelación por inasistencia (16 min), aplicada de forma idéntica tanto a
    una reserva estándar (4 personas) como a un grupo grande (6 personas).
    """
    politica = PoliticaDeReserva()
    mesa_estandar = Mesa(
        numero_mesa=3,
        capacidad_minima=2,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    mesa_grande = Mesa(
        numero_mesa=12,
        capacidad_minima=4,
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )

    cliente_estandar = Cliente(
        id_cliente="CLI-601A",
        nombre_completo="Sofía Vargas",
        telefono="3006660101",
        correo_electronico="sofia.vargas@terra.test",
    )
    cliente_grande = Cliente(
        id_cliente="CLI-601B",
        nombre_completo="Ricardo Patiño",
        telefono="3006660102",
        correo_electronico="ricardo.patino@terra.test",
    )

    hora_reserva = fecha_base + timedelta(hours=2)
    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)

    reserva_estandar = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_estandar,
        mesa=mesa_estandar,
        fecha_hora=hora_reserva,
        personas=4,
        acepta_politica=True,
        ahora=fecha_base,
    )
    reserva_grande = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_grande,
        mesa=mesa_grande,
        fecha_hora=hora_reserva,
        personas=6,
        acepta_politica=True,
        ahora=fecha_base,
    )

    recepcion_ctrl = RecepcionController(
        politica=politica,
        servicio_correo=correo_exitoso,
        reservas=[reserva_estandar, reserva_grande],
    )

    # Vencimiento por inasistencia de ambos grupos
    hora_venc_estandar = hora_reserva + timedelta(minutes=16)
    hora_venc_grande = hora_reserva + timedelta(minutes=21)

    assert recepcion_ctrl.procesar_check_in(reserva_estandar, ahora=hora_venc_estandar) is False
    assert recepcion_ctrl.procesar_check_in(reserva_grande, ahora=hora_venc_grande) is False

    # Intento de reconciliación exactamente 16 min después de la cancelación (prohibido por RF13)
    hora_intento_estandar = hora_venc_estandar + timedelta(minutes=16)
    hora_intento_grande = hora_venc_grande + timedelta(minutes=16)

    reconciliacion_estandar = recepcion_ctrl.reconciliar_asistencia(
        reserva=reserva_estandar,
        motivo_demora="Llegada fuera de ventana estándar",
        ahora=hora_intento_estandar,
    )
    reconciliacion_grande = recepcion_ctrl.reconciliar_asistencia(
        reserva=reserva_grande,
        motivo_demora="Llegada fuera de ventana grupo grande",
        ahora=hora_intento_grande,
    )

    # Ninguna de las dos puede reconciliarse; mesas libres y strikes activos conservados
    assert reconciliacion_estandar is False
    assert reserva_estandar.estado == EstadoReserva.CANCELADA_INASISTENCIA
    assert mesa_estandar.esta_disponible(hora_reserva, 4) is True
    assert cliente_estandar.contar_strikes_activos(hora_intento_estandar) == 1

    assert reconciliacion_grande is False
    assert reserva_grande.estado == EstadoReserva.CANCELADA_INASISTENCIA
    assert mesa_grande.esta_disponible(hora_reserva, 6) is True
    assert cliente_grande.contar_strikes_activos(hora_intento_grande) == 1


def test_cp6_2_escenario_cena_aniversario_correo_caido_y_prohibicion_strike_cancelar_admin(
    fecha_base,
    correo_caido,
):
    """
    CP6.2 (RF04, RF06, RF09, RF10, RF11, RF14, RNF05):
    Escenario real con tropiezos — «La cena de aniversario en el salón principal»:
    1) Recepción ubica por teléfono la reserva de doña Claudia para 6 personas.
    2) Llega a los 21 min -> vence por inasistencia y recibe 1 strike.
    3) A los 10 min solicita reconciliación con el servicio de correo caído -> se
       reconcilia, reocupa mesa y revierte strike sin abortar.
    4) Llegan 2 invitados adicionales sin mesa más grande disponible -> conserva 6.
    5) Solicita cancelación administrativa -> se libera la mesa, se prohíbe generar
       strikes (0 activos) y todas las auditorías previas permanecen inalteradas.
    """
    politica = PoliticaDeReserva()
    mesa_aniversario = Mesa(
        numero_mesa=8,
        capacidad_minima=4,
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(id_area="AREA-01", nombre_area="Salón Principal", mesas=[mesa_aniversario])
    claudia = Cliente(
        id_cliente="CLI-602",
        nombre_completo="Claudia Morales",
        telefono="3117770602",
        correo_electronico="claudia.morales@terra.test",
    )

    hora_reserva = fecha_base + timedelta(hours=2)
    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_caido)
    reserva = reserva_ctrl.crear_reserva_rapida(
        cliente=claudia,
        mesa=mesa_aniversario,
        fecha_hora=hora_reserva,
        personas=6,
        acepta_politica=True,
        ahora=fecha_base,
    )

    recepcion_ctrl = RecepcionController(
        politica=politica,
        servicio_correo=correo_caido,
        reservas=[reserva],
    )

    # 1. Búsqueda por teléfono (RF09)
    encontrada = recepcion_ctrl.buscar_reserva(claudia.telefono)
    assert encontrada is reserva

    # 2. Llegada con 21 min de retraso: vence tolerancia de grupo grande (RF04, RF06)
    hora_inasistencia = hora_reserva + timedelta(minutes=21)
    assert recepcion_ctrl.procesar_check_in(encontrada, ahora=hora_inasistencia) is False
    assert encontrada.estado == EstadoReserva.CANCELADA_INASISTENCIA
    assert mesa_aniversario.esta_disponible(hora_reserva, 6) is True
    assert claudia.contar_strikes_activos(hora_inasistencia) == 1

    auditoria_tras_inasistencia = [registro.motivo for registro in encontrada.auditorias]

    # 3. Reconciliación a los 10 min con ServicioCorreo caído (RF10, RF06, RNF05)
    hora_reconciliacion = hora_inasistencia + timedelta(minutes=10)
    motivo_reconciliacion = "Trancón en la avenida principal por accidente"
    reconciliada = recepcion_ctrl.reconciliar_asistencia(
        reserva=encontrada,
        motivo_demora=motivo_reconciliacion,
        ahora=hora_reconciliacion,
    )

    assert reconciliada is True
    assert encontrada.estado == EstadoReserva.RECONCILIADA
    assert mesa_aniversario.esta_disponible(hora_reserva, 6) is False
    assert claudia.contar_strikes_activos(hora_reconciliacion) == 0

    auditoria_tras_reconciliacion = [registro.motivo for registro in encontrada.auditorias]
    assert auditoria_tras_reconciliacion[: len(auditoria_tras_inasistencia)] == auditoria_tras_inasistencia
    assert any(motivo_reconciliacion in motivo for motivo in auditoria_tras_reconciliacion)

    # 4. Llegan 2 invitados adicionales y no hay mesa con mayor capacidad (RF14)
    assert recepcion_ctrl.ajustar_capacidad(encontrada, area, personas_extra=2) is False
    assert encontrada.cantidad_personas == 6

    # 5. Cancelación administrativa en recepción: prohibición de strike e inalterabilidad de auditoría (RF11, RF14, RF06)
    hora_cancelacion = hora_reconciliacion + timedelta(minutes=2)
    motivo_cancelacion = "Grupo de 8 personas no cabe en mesa de 6; cancelación en recepción"
    recepcion_ctrl.cancelar_admin(
        reserva=encontrada,
        motivo=motivo_cancelacion,
        ahora=hora_cancelacion,
    )

    assert encontrada.estado == EstadoReserva.CANCELADA_ADMIN
    assert mesa_aniversario.esta_disponible(hora_reserva, 6) is True
    assert claudia.contar_strikes_activos(hora_cancelacion) == 0

    auditoria_final = [registro.motivo for registro in encontrada.auditorias]
    assert auditoria_final[: len(auditoria_tras_reconciliacion)] == auditoria_tras_reconciliacion
    assert len(auditoria_final) > len(auditoria_tras_reconciliacion)
    assert any(motivo_cancelacion in motivo for motivo in auditoria_final)