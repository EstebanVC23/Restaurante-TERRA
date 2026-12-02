"""Sesión 04 — Pruebas de Componentes y de Interfaz (CU01-TERRA).

Valida la integración del componente `RecepcionController` con las clases reales
de dominio (`Reserva`, `Cliente`, `Mesa`, `AreaFisica`, `Strike`, `RegistroAuditoria`)
y los dobles externos de `ServicioCorreo` provistos en `tests/conftest.py`:
- CP4.1: Búsqueda por teléfono y reconciliación resiliente ante falla de `ServicioCorreo`
  (RF06, RF09, RF10, RNF05).
- CP4.2: Búsqueda por nombre, rechazo de ajuste de capacidad sin mesas adicionales y
  cancelación administrativa sin strike (RF06, RF09, RF11, RF14).
"""

from datetime import datetime

from terra.controladores.recepcion_controller import RecepcionController
from terra.dominio.auditoria import RegistroAuditoria
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva


def test_cp4_1_reconciliacion_resiliente_ante_falla_de_servicio_correo(
    correo_caido,
) -> None:
    """CP4.1 (RF06, RF09, RF10, RNF05): Reconcilia y revierte strike aunque `ServicioCorreo` falle."""
    # 1. Preparación
    politica = PoliticaDeReserva()
    fecha_hora = datetime(2026, 12, 1, 19, 0)
    ahora_creacion = datetime(2026, 12, 1, 17, 0)
    ahora_vencido = datetime(2026, 12, 1, 19, 16)
    ahora_reconciliacion = datetime(2026, 12, 1, 19, 28)

    mesa = Mesa(
        numero_mesa=3,
        capacidad_minima=1,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(id_area="AREA-01", nombre_area="Salón Principal", mesas=[mesa])
    cliente = Cliente(
        id_cliente="CLI-S04-1",
        nombre_completo="Daniela Torres",
        telefono="3105559988",
        correo_electronico="daniela@terra.co",
    )
    reserva = cliente.crear_reserva(
        fecha_hora=fecha_hora,
        personas=4,
        mesa=mesa,
        politica=politica,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    reserva.cancelar_por_inasistencia(ahora_vencido)
    auditorias_previas = len(reserva.auditorias)
    motivo_demora = "Congestión vial"

    recepcion_controller = RecepcionController(
        politica=politica,
        servicio_correo=correo_caido,
        reservas=[reserva],
    )

    # 2. Llamada
    reserva_encontrada = recepcion_controller.buscar_reserva("3105559988")
    reconciliada = recepcion_controller.reconciliar_asistencia(
        reserva=reserva_encontrada,
        motivo_demora=motivo_demora,
        ahora=ahora_reconciliacion,
    )

    # 3. Aserción
    assert reserva_encontrada is reserva
    assert reconciliada is True
    assert reserva.estado == EstadoReserva.RECONCILIADA
    assert mesa.esta_disponible(fecha_hora, 4) is False
    assert area.buscar_mesa_adecuada(fecha_hora, 4) is None
    assert cliente.contar_strikes_activos(ahora_reconciliacion) == 0
    assert len(cliente.strikes) == 1
    assert cliente.strikes[-1].es_vigente(ahora_reconciliacion) is False
    assert len(reserva.auditorias) == auditorias_previas + 1
    assert isinstance(reserva.auditorias[-1], RegistroAuditoria)
    assert reserva.auditorias[-1].motivo == motivo_demora


def test_cp4_2_exceso_de_personas_sin_mesa_adicional_y_cancelacion_admin_sin_strike(
    correo_exitoso,
) -> None:
    """CP4.2 (RF06, RF09, RF11, RF14): Sin mesa adicional permite cancelar en recepción sin strike."""
    # 1. Preparación
    politica = PoliticaDeReserva()
    fecha_hora = datetime(2026, 12, 1, 20, 0)
    ahora_creacion = datetime(2026, 12, 1, 18, 0)
    ahora_llegada = datetime(2026, 12, 1, 20, 5)

    mesa = Mesa(
        numero_mesa=4,
        capacidad_minima=1,
        capacidad_maxima=2,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(id_area="AREA-01", nombre_area="Terraza", mesas=[mesa])
    cliente = Cliente(
        id_cliente="CLI-S04-2",
        nombre_completo="Sofía Mendoza",
        telefono="3125557788",
        correo_electronico="sofia@terra.co",
    )
    reserva = cliente.crear_reserva(
        fecha_hora=fecha_hora,
        personas=2,
        mesa=mesa,
        politica=politica,
        acepta_politica=True,
        ahora=ahora_creacion,
    )
    auditorias_previas = len(reserva.auditorias)
    motivo_cancelacion = "Cliente decide cancelar por falta de cupo adicional"

    recepcion_controller = RecepcionController(
        politica=politica,
        servicio_correo=correo_exitoso,
        reservas=[reserva],
    )

    # 2. Llamada
    reserva_encontrada = recepcion_controller.buscar_reserva("Sofía Mendoza")
    ajuste_ok = recepcion_controller.ajustar_capacidad(
        reserva=reserva_encontrada,
        area=area,
        personas_extra=3,
    )
    recepcion_controller.cancelar_admin(
        reserva=reserva_encontrada,
        motivo=motivo_cancelacion,
        ahora=ahora_llegada,
    )

    # 3. Aserción
    assert reserva_encontrada is reserva
    assert ajuste_ok is False
    assert reserva.cantidad_personas == 2
    assert reserva.estado == EstadoReserva.CANCELADA_ADMIN
    assert mesa.esta_disponible(fecha_hora, 2) is True
    assert area.buscar_mesa_adecuada(fecha_hora, 2) is mesa
    assert cliente.contar_strikes_activos(ahora_llegada) == 0
    assert len(cliente.strikes) == 0
    assert len(reserva.auditorias) == auditorias_previas + 1
    assert isinstance(reserva.auditorias[-1], RegistroAuditoria)
    assert reserva.auditorias[-1].motivo == motivo_cancelacion