"""Sesión 04 — Pruebas de componentes para CU03-TERRA (Diligenciar reserva rápida).

Cobertura de la sesión (serie CP12):
- CP12: Tolerancia a fallas en la interfaz externa de notificaciones (RNF05, RF02, RF06, RF08).
- CP12.1: Integración de componentes del dominio (ReservaController, Cliente, AreaFisica, Mesa y
  PoliticaDeReserva) en reserva paralela sobre mesas distintas (RF02, RF06, RF08, CU06, CU07).

Contrato base:
- Todas las clases del componente de dominio son REALES; solo se simula el servicio externo de correo
  mediante las fixtures `correo_caido` y `correo_exitoso` de `tests/conftest.py`.
- Las pruebas llaman únicamente a la interfaz pública del componente (`ReservaController`).
- Fase TDD en ROJO: `src/terra/` permanece vacío.
"""

from datetime import datetime, timedelta
from uuid import UUID

from terra.controladores.reserva_controller import ReservaController
from terra.dominio.auditoria import RegistroAuditoria
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva


def test_cp12_confirmacion_y_auditoria_persisten_aunque_falle_servicio_correo(
    fecha_base: datetime,
    correo_caido,
) -> None:
    """CP12 — Falla del servicio externo de correo no aborta la reserva ni la auditoría (RNF05)."""
    # 1. Preparación (clases del componente reales; solo el servicio externo de correo es simulado)
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=1)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_caido,
    )
    mesa = Mesa(
        numero_mesa=1,
        capacidad_minima=2,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(
        id_area="AREA-01",
        nombre_area="Salón principal",
        mesas=[mesa],
    )
    cliente = Cliente(
        id_cliente="CLI-S04-01",
        nombre_completo="Camila Duarte",
        telefono="+57 312 888 9900",
        correo_electronico="camila.duarte@correo.com",
        strikes=[],
    )

    # 2. Llamada (únicamente a través de la interfaz del componente)
    reserva = reserva_controller.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa,
        fecha_hora=fecha_hora_reserva,
        personas=4,
        acepta_politica=True,
        ahora=ahora,
    )

    # 3. Aserción (revisión del estado final de todas las clases del componente)
    assert reserva.estado == EstadoReserva.CONFIRMADA
    assert isinstance(reserva.uuid, str)
    assert UUID(reserva.uuid).version == 4
    assert reserva in cliente.reservas

    mesas_disponibles = reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_reserva,
        personas=4,
    )
    assert mesa not in mesas_disponibles

    assert len(reserva.auditorias) >= 1
    assert all(
        isinstance(registro, RegistroAuditoria) for registro in reserva.auditorias
    )
    assert any(registro.fecha_hora == ahora for registro in reserva.auditorias)


def test_cp12_1_integracion_componentes_en_reserva_paralela_en_mesas_distintas(
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP12.1 — Colaboración de componentes reales en dos reservas paralelas válidas (RF02, RF08)."""
    # 1. Preparación (clases reales del componente y servicio externo de correo operativo)
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=1)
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
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(
        id_area="AREA-01",
        nombre_area="Salón principal",
        mesas=[mesa_1, mesa_2],
    )
    cliente = Cliente(
        id_cliente="CLI-S04-02",
        nombre_completo="Santiago Mejía",
        telefono="+57 314 222 6677",
        correo_electronico="santiago.mejia@correo.com",
        strikes=[],
    )

    # 2. Llamada (dos solicitudes consecutivas por la interfaz del componente en mesas distintas)
    reserva_1 = reserva_controller.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa_1,
        fecha_hora=fecha_hora_reserva,
        personas=4,
        acepta_politica=True,
        ahora=ahora,
    )
    reserva_2 = reserva_controller.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa_2,
        fecha_hora=fecha_hora_reserva,
        personas=6,
        acepta_politica=True,
        ahora=ahora,
    )

    # 3. Aserción (consistencia de estado entre Reserva, Mesa, AreaFisica, Cliente y Auditoría)
    assert reserva_1.estado == EstadoReserva.CONFIRMADA
    assert reserva_2.estado == EstadoReserva.CONFIRMADA
    assert UUID(reserva_1.uuid).version == 4
    assert UUID(reserva_2.uuid).version == 4
    assert reserva_1.uuid != reserva_2.uuid
    assert reserva_1.tolerancia_minutos == 15
    assert reserva_2.tolerancia_minutos == 20
    assert len(cliente.reservas) == 2

    mesas_disponibles = reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_reserva,
        personas=4,
    )
    assert mesa_1 not in mesas_disponibles
    assert mesa_2 not in mesas_disponibles
    assert len(reserva_1.auditorias) >= 1
    assert len(reserva_2.auditorias) >= 1