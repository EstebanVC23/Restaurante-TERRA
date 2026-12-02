"""Sesión 06 (Parte B) — Pruebas de versiones para CU03-TERRA (requerimientos y escenario).

Cobertura de la sesión (serie CP14):
- CP14: Prueba basada en requerimientos sobre una prohibición explícita de RF02 (no permitir
  reservas paralelas en la misma fecha y franja si el cliente registra strikes activos).
- CP14.1: Prueba de escenario de uso real («Cena de cumpleaños de don Ricardo») combinando
  7 requerimientos (RF01, RF02, RF04, RF06, RF07, RF08 y RNF05).

Contrato base:
- Enfoque de caja negra sobre la interfaz del sistema (`ReservaController`), sin tocar internals.
- Reloj inyectado `ahora: datetime` mediante `fecha_base` y dobles de correo de `tests/conftest.py`.
- Fase TDD en ROJO: `src/terra/` permanece vacío.
"""

from datetime import datetime, timedelta
from uuid import UUID
import pytest

from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva
from terra.dominio.strike import Strike


def test_cp14_prohibicion_reserva_paralela_con_strike_activo(
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP14 — Prueba de prohibición (RF02): cliente con 1 strike activo no puede reservar 2 mesas."""
    # 1. Preparación
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=3)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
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
    area = AreaFisica(
        id_area="AREA-01",
        nombre_area="Salón principal",
        mesas=[mesa_1, mesa_2],
    )
    strike_activo = Strike(
        id_strike="STR-S06-01",
        fecha_hora=fecha_base - timedelta(days=40),
        motivo="Inasistencia",
        vigente=True,
        fecha_vencimiento=fecha_base + timedelta(days=140),
    )
    cliente = Cliente(
        id_cliente="CLI-S06-01",
        nombre_completo="Juliana Herrera",
        telefono="+57 311 333 4455",
        correo_electronico="juliana.herrera@correo.com",
        strikes=[strike_activo],
    )

    # 2. Llamada: primera reserva válida en mesa 1; segunda paralela en mesa 2 debe prohibirse
    primera_reserva = reserva_controller.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa_1,
        fecha_hora=fecha_hora_reserva,
        personas=4,
        acepta_politica=True,
        ahora=ahora,
    )

    with pytest.raises(ValueError):
        reserva_controller.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa_2,
            fecha_hora=fecha_hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=ahora,
        )

    # 3. Aserción: primera reserva intacta, mesa 2 sigue libre y sin segunda reserva registrada
    assert primera_reserva.estado == EstadoReserva.CONFIRMADA
    assert len(cliente.reservas) == 1
    disponibles = reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_reserva,
        personas=4,
    )
    assert mesa_1 not in disponibles
    assert mesa_2 in disponibles


def test_cp14_1_escenario_don_ricardo_cena_familiar_con_tropiezos(
    fecha_base: datetime,
    correo_caido,
) -> None:
    """CP14.1 — Escenario real combinando RF01, RF02, RF04, RF06, RF07, RF08 y RNF05."""
    # 1. Preparación: don Ricardo tuvo un strike hace 7 meses (ya vencido) y el correo falla hoy
    ahora = fecha_base
    fecha_hora_cena = fecha_base + timedelta(days=4)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_caido,
    )
    mesa_familia = Mesa(
        numero_mesa=6,
        capacidad_minima=4,
        capacidad_maxima=8,
        estado_operativo="DISPONIBLE",
    )
    mesa_amigos = Mesa(
        numero_mesa=7,
        capacidad_minima=2,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(
        id_area="AREA-01",
        nombre_area="Salón principal",
        mesas=[mesa_familia, mesa_amigos],
    )
    strike_vencido = Strike(
        id_strike="STR-S06-02",
        fecha_hora=fecha_base - timedelta(days=210),
        motivo="Cancelación tardía",
        vigente=True,
        fecha_vencimiento=fecha_base - timedelta(days=30),
    )
    don_ricardo = Cliente(
        id_cliente="CLI-S06-02",
        nombre_completo="Ricardo Patiño",
        telefono="+57 310 999 0011",
        correo_electronico="ricardo.patino@correo.com",
        strikes=[strike_vencido],
    )

    # 2. Llamada — Momento 1 (tropiezo RF07): olvida aceptar la política
    with pytest.raises(ValueError):
        reserva_controller.crear_reserva_rapida(
            cliente=don_ricardo,
            mesa=mesa_familia,
            fecha_hora=fecha_hora_cena,
            personas=6,
            acepta_politica=False,
            ahora=ahora,
        )

    # Momento 2 (RF01, RF04, RF06, RF08, RNF05): acepta política aunque el correo esté caído
    reserva_familia = reserva_controller.crear_reserva_rapida(
        cliente=don_ricardo,
        mesa=mesa_familia,
        fecha_hora=fecha_hora_cena,
        personas=6,
        acepta_politica=True,
        ahora=ahora,
    )

    # Momento 3 (RF02): con 0 strikes activos, agrega una segunda mesa para 4 amigos
    reserva_amigos = reserva_controller.crear_reserva_rapida(
        cliente=don_ricardo,
        mesa=mesa_amigos,
        fecha_hora=fecha_hora_cena,
        personas=4,
        acepta_politica=True,
        ahora=ahora,
    )

    # 3. Aserción — Estado final consistente en todo el escenario
    assert reserva_familia.estado == EstadoReserva.CONFIRMADA
    assert reserva_familia.tolerancia_minutos == 20
    assert UUID(reserva_familia.uuid).version == 4
    assert len(reserva_familia.auditorias) >= 1

    assert reserva_amigos.estado == EstadoReserva.CONFIRMADA
    assert reserva_amigos.tolerancia_minutos == 15
    assert UUID(reserva_amigos.uuid).version == 4
    assert reserva_amigos.uuid != reserva_familia.uuid
    assert len(reserva_amigos.auditorias) >= 1

    assert len(don_ricardo.reservas) == 2
    disponibles = reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_cena,
        personas=4,
    )
    assert mesa_familia not in disponibles
    assert mesa_amigos not in disponibles