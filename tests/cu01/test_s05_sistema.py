"""
Sesión 05 — Pruebas del sistema (CU01-TERRA).

Valida flujos completos de punta a punta a través de los controladores reales
(`ReservaController` y `RecepcionController`) y las entidades de dominio reales,
usando únicamente los dobles de `ServicioCorreo` inyectados desde `tests/conftest.py`.
"""

from datetime import timedelta

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva


def test_cp5_1_flujo_e2e_grupo_grande_inasistencia_reconciliacion_correo_lento_y_cupo_original(
    fecha_base,
    correo_lento,
):
    """
    CP5.1 (RF04, RF06, RF09, RF10, RF14, RNF05):
    Flujo integrado de grupo grande (6 personas):
    1) Búsqueda en recepción por UUID.
    2) Vencimiento por inasistencia a los 21 min (> 20 min de tolerancia).
    3) Reconciliación dentro de la ventana de 15 min con servicio de correo lento.
    4) Solicitud de 2 personas adicionales sin mesa más grande disponible,
       conservando el cupo original de 6 personas y toda la auditoría.
    """
    politica = PoliticaDeReserva()
    mesa_grande = Mesa(
        numero_mesa=10,
        capacidad_minima=4,
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(id_area="AREA-01", nombre_area="Salón Principal", mesas=[mesa_grande])
    cliente = Cliente(
        id_cliente="CLI-501",
        nombre_completo="Martín Gómez",
        telefono="3005550101",
        correo_electronico="martin.gomez@terra.test",
    )

    hora_reserva = fecha_base + timedelta(hours=2)
    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_lento)
    reserva = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa_grande,
        fecha_hora=hora_reserva,
        personas=6,
        acepta_politica=True,
        ahora=fecha_base,
    )

    recepcion_ctrl = RecepcionController(
        politica=politica,
        servicio_correo=correo_lento,
        reservas=[reserva],
    )

    # 1. Consulta en recepción por UUID (RF09)
    reserva_encontrada = recepcion_ctrl.buscar_reserva(reserva.uuid)
    assert reserva_encontrada is reserva

    # 2. Llegada a los 21 min: supera tolerancia de 20 min para grupo grande (RF04, RF06)
    hora_inasistencia = hora_reserva + timedelta(minutes=21)
    checkin_exitoso = recepcion_ctrl.procesar_check_in(
        reserva=reserva_encontrada,
        ahora=hora_inasistencia,
    )

    assert checkin_exitoso is False
    assert reserva_encontrada.estado == EstadoReserva.CANCELADA_INASISTENCIA
    assert mesa_grande.esta_disponible(hora_reserva, 6) is True
    assert cliente.contar_strikes_activos(hora_inasistencia) == 1

    # 3. Reconciliación a los 10 min pos-vencimiento con correo lento (RF10, RF06, RNF05)
    hora_reconciliacion = hora_inasistencia + timedelta(minutes=10)
    motivo_demora = "Retraso por lluvia fuerte en el ingreso"
    reconciliacion_exitosa = recepcion_ctrl.reconciliar_asistencia(
        reserva=reserva_encontrada,
        motivo_demora=motivo_demora,
        ahora=hora_reconciliacion,
    )

    assert reconciliacion_exitosa is True
    assert reserva_encontrada.estado == EstadoReserva.RECONCILIADA
    assert mesa_grande.esta_disponible(hora_reserva, 6) is False
    assert cliente.contar_strikes_activos(hora_reconciliacion) == 0
    assert len(reserva_encontrada.auditorias) >= 3
    assert any(motivo_demora in registro.motivo for registro in reserva_encontrada.auditorias)

    # 4. Llegada con 2 personas extra sin mesas adicionales en el área (RF14)
    ajuste_exitoso = recepcion_ctrl.ajustar_capacidad(
        reserva=reserva_encontrada,
        area=area,
        personas_extra=2,
    )

    assert ajuste_exitoso is False
    assert reserva_encontrada.cantidad_personas == 6
    assert reserva_encontrada.estado == EstadoReserva.RECONCILIADA
    assert mesa_grande.esta_disponible(hora_reserva, 6) is False


def test_cp5_2_operacion_simultanea_dos_reservas_check_in_y_cancelacion_admin(
    fecha_base,
    correo_exitoso,
):
    """
    CP5.2 (RF03, RF06, RF09, RF11):
    Operación integrada de dos reservas simultáneas en el mismo salón:
    - Reserva 1: consultada por UUID, ingresa a los 10 min -> CUMPLIDA, mesa ocupada, 0 strikes.
    - Reserva 2: consultada por teléfono, cancelada por administración -> CANCELADA_ADMIN,
      mesa liberada, 0 strikes y auditorías independientes sin interferencia.
    """
    politica = PoliticaDeReserva()
    mesa_1 = Mesa(
        numero_mesa=1,
        capacidad_minima=2,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    mesa_2 = Mesa(
        numero_mesa=2,
        capacidad_minima=2,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    _area = AreaFisica(id_area="AREA-01", nombre_area="Salón Principal", mesas=[mesa_1, mesa_2])

    cliente_1 = Cliente(
        id_cliente="CLI-502A",
        nombre_completo="Laura Restrepo",
        telefono="3005550201",
        correo_electronico="laura.restrepo@terra.test",
    )
    cliente_2 = Cliente(
        id_cliente="CLI-502B",
        nombre_completo="Andrés Mejía",
        telefono="3005550202",
        correo_electronico="andres.mejia@terra.test",
    )

    hora_reserva = fecha_base + timedelta(hours=2)
    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
    reserva_1 = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_1,
        mesa=mesa_1,
        fecha_hora=hora_reserva,
        personas=4,
        acepta_politica=True,
        ahora=fecha_base,
    )
    reserva_2 = reserva_ctrl.crear_reserva_rapida(
        cliente=cliente_2,
        mesa=mesa_2,
        fecha_hora=hora_reserva,
        personas=4,
        acepta_politica=True,
        ahora=fecha_base,
    )

    recepcion_ctrl = RecepcionController(
        politica=politica,
        servicio_correo=correo_exitoso,
        reservas=[reserva_1, reserva_2],
    )

    hora_operacion = hora_reserva + timedelta(minutes=10)

    # Reserva 1: consulta por UUID y check-in dentro de tolerancia estándar (RF09, RF03, RF06)
    r1_encontrada = recepcion_ctrl.buscar_reserva(reserva_1.uuid)
    assert r1_encontrada is reserva_1
    checkin_r1 = recepcion_ctrl.procesar_check_in(reserva=r1_encontrada, ahora=hora_operacion)

    assert checkin_r1 is True
    assert reserva_1.estado == EstadoReserva.CUMPLIDA
    assert mesa_1.esta_disponible(hora_reserva, 4) is False
    assert cliente_1.contar_strikes_activos(hora_operacion) == 0

    # Reserva 2: consulta por teléfono y cancelación administrativa sin strike (RF09, RF11, RF06)
    r2_encontrada = recepcion_ctrl.buscar_reserva(cliente_2.telefono)
    assert r2_encontrada is reserva_2
    motivo_cancelacion = "Cliente avisa imprevisto personal en recepción"
    recepcion_ctrl.cancelar_admin(
        reserva=r2_encontrada,
        motivo=motivo_cancelacion,
        ahora=hora_operacion,
    )

    assert reserva_2.estado == EstadoReserva.CANCELADA_ADMIN
    assert mesa_2.esta_disponible(hora_reserva, 4) is True
    assert cliente_2.contar_strikes_activos(hora_operacion) == 0

    # Verificación de aislamiento entre reservas y auditorías independientes (RF06)
    assert reserva_1.estado == EstadoReserva.CUMPLIDA
    assert mesa_1.esta_disponible(hora_reserva, 4) is False
    assert len(reserva_1.auditorias) >= 2
    assert len(reserva_2.auditorias) >= 2
    assert any(motivo_cancelacion in registro.motivo for registro in reserva_2.auditorias)