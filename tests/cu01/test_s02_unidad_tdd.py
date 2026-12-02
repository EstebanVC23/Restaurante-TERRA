"""Sesión 02 — Pruebas de Unidad y TDD (Fase Rojo) para CU01-TERRA.

Pruebas congeladas antes de implementar `src/terra/` (Fase Red de TDD):
- CP2.1: Inasistencia tras 15 min, liberación de mesa, emisión de strike (+6 meses),
  registro completo de auditoría y cierre de reconciliación > 15 min (RF03, RF06, RF13).
- CP2.2: Tolerancia extendida (20 min, >= 6 personas), reconciliación con reversión de strike,
  check-in puntual (CUMPLIDA) y cancelación administrativa sin strike (RF03, RF04, RF06, RF10, RF11).
"""

from datetime import datetime

from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import Mesa
from terra.dominio.politica import PoliticaDeReserva


def test_cp2_1_inasistencia_strike_auditoria_y_cierre_reconciliacion() -> None:
    """CP2.1 (RF03, RF06, RF13): Cancela por inasistencia, audita, asigna strike y bloquea reconciliación tardía."""
    # 1. Preparación
    politica = PoliticaDeReserva()
    fecha_hora = datetime(2026, 12, 1, 19, 0)
    ahora_creacion = datetime(2026, 12, 1, 17, 0)
    ahora_vencido = datetime(2026, 12, 1, 19, 16)
    ahora_fuera_ventana = datetime(2026, 12, 1, 19, 31)  # 16 min pos-vencimiento (> 15 min)

    mesa = Mesa(
        numero_mesa=1,
        capacidad_minima=1,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    cliente = Cliente(
        id_cliente="CLI-001",
        nombre_completo="Laura Gómez",
        telefono="3001112233",
        correo_electronico="laura@terra.co",
    )
    reserva = cliente.crear_reserva(
        fecha_hora=fecha_hora,
        personas=4,
        mesa=mesa,
        politica=politica,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    auditorias_previas = len(reserva.auditorias)

    # 2. Llamada
    ha_vencido = reserva.ha_vencido_tolerancia(ahora_vencido)
    reserva.cancelar_por_inasistencia(ahora_vencido)
    puede_reconciliar_tarde = reserva.evaluar_reconciliacion(ahora_fuera_ventana)

    # 3. Aserción
    # Validación de atributos iniciales de Reserva, Mesa y Cliente
    assert reserva in cliente.reservas
    assert reserva.uuid != ""
    assert reserva.fecha_hora == fecha_hora
    assert reserva.cantidad_personas == 4
    assert reserva.politica_aceptada is True
    assert reserva.mesa is mesa
    assert mesa.numero_mesa == 1
    assert mesa.capacidad_maxima == 4

    # Validación de regla de tolerancia estándar e inasistencia (RF03)
    assert ha_vencido is True
    assert politica.obtener_tolerancia(4) == 15
    assert reserva.tolerancia_minutos == 15
    assert reserva.fecha_hora_vencimiento == datetime(2026, 12, 1, 19, 15)
    assert reserva.estado == EstadoReserva.CANCELADA_INASISTENCIA
    assert mesa.esta_disponible(fecha_hora, 4) is True

    # Validación completa de Strike y vigencia de 6 meses
    assert cliente.contar_strikes_activos(ahora_vencido) == 1
    strike_emitido = cliente.strikes[-1]
    assert strike_emitido.vigente is True
    assert strike_emitido.es_vigente(ahora_vencido) is True
    assert strike_emitido.motivo != ""
    assert strike_emitido.fecha_vencimiento == politica.calcular_vencimiento_strike(ahora_vencido)

    # Validación completa de RegistroAuditoria (RF06)
    assert len(reserva.auditorias) == auditorias_previas + 1
    auditoria = reserva.auditorias[-1]
    assert auditoria.uuid_reserva == reserva.uuid
    assert auditoria.fecha_hora == ahora_vencido
    assert auditoria.tipo_operacion != ""
    assert auditoria.detalle_cambio != ""

    # Validación de cierre estricto de reconciliación tras 15 min pos-vencimiento (RF13)
    assert puede_reconciliar_tarde is False


def test_cp2_2_reconciliacion_grupo_grande_asistencia_y_cancelacion_admin() -> None:
    """CP2.2 (RF03, RF04, RF06, RF10, RF11): Reconcilia grupo >= 6, registra check-in y cancela admin sin strike."""
    # 1. Preparación
    politica = PoliticaDeReserva()
    fecha_hora = datetime(2026, 12, 1, 19, 0)
    ahora_creacion = datetime(2026, 12, 1, 17, 0)
    ahora_llegada_puntual = datetime(2026, 12, 1, 19, 10)
    ahora_inasistencia_grupo = datetime(2026, 12, 1, 19, 21)  # > 20 min de tolerancia grupo grande
    ahora_reconciliacion = datetime(2026, 12, 1, 19, 30)      # 10 min pos-vencimiento (<= 15 min)
    ahora_cancelacion_admin = datetime(2026, 12, 1, 18, 30)

    cliente = Cliente(
        id_cliente="CLI-002",
        nombre_completo="Carlos Ruiz",
        telefono="3004445566",
        correo_electronico="carlos@terra.co",
    )
    mesa_grupo = Mesa(
        numero_mesa=10,
        capacidad_minima=4,
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )
    mesa_asistencia = Mesa(
        numero_mesa=11,
        capacidad_minima=1,
        capacidad_maxima=2,
        estado_operativo="DISPONIBLE",
    )
    mesa_admin = Mesa(
        numero_mesa=12,
        capacidad_minima=1,
        capacidad_maxima=2,
        estado_operativo="DISPONIBLE",
    )

    reserva_grupo = cliente.crear_reserva(
        fecha_hora=fecha_hora,
        personas=6,
        mesa=mesa_grupo,
        politica=politica,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    reserva_asistencia = cliente.crear_reserva(
        fecha_hora=fecha_hora,
        personas=2,
        mesa=mesa_asistencia,
        politica=politica,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    reserva_admin = cliente.crear_reserva(
        fecha_hora=fecha_hora,
        personas=2,
        mesa=mesa_admin,
        politica=politica,
        acepta_politica=True,
        ahora=ahora_creacion,
    )

    # Precondición de reconciliación: grupo grande vence tras 20 min y recibe 1 strike
    reserva_grupo.cancelar_por_inasistencia(ahora_inasistencia_grupo)
    auditorias_previas_grupo = len(reserva_grupo.auditorias)
    motivo_demora = "Retraso por tráfico en vía principal"
    motivo_admin = "Cierre de salón por mantenimiento"

    # 2. Llamada
    puede_reconciliar = reserva_grupo.evaluar_reconciliacion(ahora_reconciliacion)
    reconciliada = reserva_grupo.reconciliar(
        motivo_demora=motivo_demora,
        ahora=ahora_reconciliacion,
    )
    asistencia_ok = reserva_asistencia.registrar_asistencia(ahora_llegada_puntual)
    reserva_admin.cancelar_admin(motivo=motivo_admin, ahora=ahora_cancelacion_admin)

    # 3. Aserción
    # Reconciliación de grupo grande (>= 6 personas) y anulación de strike (RF04, RF10, RF06)
    assert politica.obtener_tolerancia(6) == 20
    assert reserva_grupo.tolerancia_minutos == 20
    assert reserva_grupo.fecha_hora_vencimiento == datetime(2026, 12, 1, 19, 20)
    assert puede_reconciliar is True
    assert reconciliada is True
    assert reserva_grupo.estado == EstadoReserva.RECONCILIADA
    assert mesa_grupo.esta_disponible(fecha_hora, 6) is False
    assert cliente.strikes[-1].vigente is False
    assert cliente.strikes[-1].es_vigente(ahora_reconciliacion) is False
    assert cliente.contar_strikes_activos(ahora_reconciliacion) == 0
    assert len(reserva_grupo.auditorias) == auditorias_previas_grupo + 1
    assert reserva_grupo.auditorias[-1].motivo == motivo_demora
    assert reserva_grupo.auditorias[-1].uuid_reserva == reserva_grupo.uuid

    # Check-in puntual en dominio: CONFIRMADA -> CUMPLIDA (RF03)
    assert asistencia_ok is True
    assert reserva_asistencia.estado == EstadoReserva.CUMPLIDA
    assert mesa_asistencia.esta_disponible(fecha_hora, 2) is False

    # Cancelación administrativa sin generar strike: CONFIRMADA -> CANCELADA_ADMIN (RF11)
    assert reserva_admin.estado == EstadoReserva.CANCELADA_ADMIN
    assert mesa_admin.esta_disponible(fecha_hora, 2) is True
    assert cliente.contar_strikes_activos(ahora_reconciliacion) == 0