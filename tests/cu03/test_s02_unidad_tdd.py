"""Sesión 02 — Pruebas de unidad TDD para CU03-TERRA (Diligenciar reserva rápida).

Cobertura de la sesión (serie CP10):
- CP10: Transición de estado BORRADOR -> CONFIRMADA en Reserva con UUID v4 y auditoría (RF06, RF07, RF08).
- CP10.1: Conteo de strikes vigentes en ventana móvil de 6 meses y habilitación en Cliente (RF01).

Contrato base:
- Un solo comportamiento verificable por prueba, con bloques Preparación / Llamada / Aserción.
- Firmas en snake_case, reloj inyectado `ahora: datetime` (fixture `fecha_base` de `tests/conftest.py`).
- Sin servicios externos involucrados (no requiere mocks).
- Fase TDD en ROJO: `src/terra/` permanece vacío.
"""

from datetime import datetime, timedelta
from uuid import UUID

from terra.dominio.auditoria import RegistroAuditoria
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import Mesa
from terra.dominio.politica import PoliticaDeReserva
from terra.dominio.reserva import Reserva
from terra.dominio.strike import Strike


def test_cp10_confirmar_reserva_transicion_borrador_a_confirmada_con_uuid_y_auditoria(
    fecha_base: datetime,
) -> None:
    """CP10 — Transición BORRADOR -> CONFIRMADA en Reserva (RF06, RF07, RF08)."""
    # 1. Preparación
    ahora = fecha_base
    mesa = Mesa(
        numero_mesa=1,
        capacidad_minima=2,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    reserva = Reserva(
        uuid="",
        fecha_hora=fecha_base + timedelta(hours=5),
        cantidad_personas=4,
        estado=EstadoReserva.BORRADOR,
        fecha_hora_creacion=fecha_base,
        tolerancia_minutos=15,
        politica_aceptada=False,
        mesa=mesa,
        auditorias=[],
    )

    # 2. Llamada
    reserva.confirmar(politica_aceptada=True, ahora=ahora)

    # 3. Aserción
    assert reserva.estado == EstadoReserva.CONFIRMADA
    assert reserva.politica_aceptada is True
    assert isinstance(reserva.uuid, str)
    assert UUID(reserva.uuid).version == 4
    assert len(reserva.auditorias) >= 1
    assert all(
        isinstance(registro, RegistroAuditoria) for registro in reserva.auditorias
    )
    assert any(registro.fecha_hora == ahora for registro in reserva.auditorias)


def test_cp10_1_habilitacion_cliente_excluye_strike_vencido_en_ventana_seis_meses(
    fecha_base: datetime,
) -> None:
    """CP10.1 — Conteo de strikes vigentes en 6 meses y habilitación del cliente (RF01)."""
    # 1. Preparación
    ahora = fecha_base
    politica = PoliticaDeReserva()
    strike_vigente_1 = Strike(
        id_strike="STR-010",
        fecha_hora=fecha_base - timedelta(days=30),
        motivo="Inasistencia",
        vigente=True,
        fecha_vencimiento=fecha_base + timedelta(days=150),
    )
    strike_vigente_2 = Strike(
        id_strike="STR-011",
        fecha_hora=fecha_base - timedelta(days=90),
        motivo="Inasistencia",
        vigente=True,
        fecha_vencimiento=fecha_base + timedelta(days=90),
    )
    # Se deja vigente=True para obligar a evaluar la fecha de vencimiento frente a `ahora`
    strike_vencido = Strike(
        id_strike="STR-012",
        fecha_hora=fecha_base - timedelta(days=210),
        motivo="Cancelación tardía",
        vigente=True,
        fecha_vencimiento=fecha_base - timedelta(days=30),
    )
    cliente = Cliente(
        id_cliente="CLI-010",
        nombre_completo="Andrés Morales",
        telefono="+57 315 444 8899",
        correo_electronico="andres.morales@correo.com",
        strikes=[strike_vigente_1, strike_vigente_2, strike_vencido],
    )

    # 2. Llamada
    strikes_activos = cliente.contar_strikes_activos(ahora=ahora)
    habilitado = cliente.puede_reservar(politica=politica, ahora=ahora)

    # 3. Aserción
    assert strike_vencido.es_vigente(ahora=ahora) is False
    assert strikes_activos == 2
    assert politica.supera_limite_strikes(strikes_activos) is False
    assert habilitado is True