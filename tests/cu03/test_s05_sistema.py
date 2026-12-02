"""Sesión 05 (Parte A) — Pruebas del sistema para CU03-TERRA (Diligenciar reserva rápida).

Cobertura de la sesión (serie CP13):
- CP13: Flujo principal integrado punta a punta para grupo grande (CU03 + CU06 + CU07;
  RF02, RF04, RF06, RF07, RF08).
- CP13.1: Alternativa del caso de uso sin aceptación de política y reintento exitoso en el
  sistema integrado (RF02, RF06, RF07, RF08).

Contrato base:
- Todos los componentes propios son REALES; solo el servicio externo de correo usa su doble
  de pruebas (`correo_exitoso` de `tests/conftest.py`).
- Las llamadas pasan únicamente por la interfaz del controlador (`ReservaController`).
- Fase TDD en ROJO: `src/terra/` permanece vacío.
"""

from datetime import datetime, timedelta
from uuid import UUID
import pytest

from terra.controladores.reserva_controller import ReservaController
from terra.dominio.auditoria import RegistroAuditoria
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva


def test_cp13_flujo_sistema_completo_reserva_grupo_grande_y_actualizacion_aforo(
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP13 — Flujo principal punta a punta de CU03-TERRA integrando CU06 y CU07."""
    # 1. Preparación (componentes reales del sistema y correo en ambiente de pruebas)
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=2)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesa_grupo = Mesa(
        numero_mesa=5,
        capacidad_minima=4,
        capacidad_maxima=8,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(
        id_area="AREA-02",
        nombre_area="Terraza",
        mesas=[mesa_grupo],
    )
    cliente = Cliente(
        id_cliente="CLI-S05-01",
        nombre_completo="Valeria Quintero",
        telefono="+57 316 400 1234",
        correo_electronico="valeria.quintero@correo.com",
        strikes=[],
    )

    # Punto de verificación previo (CU06): la mesa aparece disponible antes de reservar
    disponibles_antes = reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_reserva,
        personas=6,
    )
    assert mesa_grupo in disponibles_antes

    # 2. Llamada (operación del sistema por el controlador, sin pantalla)
    reserva = reserva_controller.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa_grupo,
        fecha_hora=fecha_hora_reserva,
        personas=6,
        acepta_politica=True,
        ahora=ahora,
    )

    # 3. Aserción (efecto verificado en todo el sistema integrado)
    assert reserva.estado == EstadoReserva.CONFIRMADA
    assert isinstance(reserva.uuid, str)
    assert UUID(reserva.uuid).version == 4
    assert reserva.tolerancia_minutos == 20
    assert reserva.politica_aceptada is True
    assert reserva in cliente.reservas

    disponibles_despues = reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_reserva,
        personas=6,
    )
    assert mesa_grupo not in disponibles_despues

    assert len(reserva.auditorias) >= 1
    assert all(
        isinstance(registro, RegistroAuditoria) for registro in reserva.auditorias
    )
    assert any(registro.fecha_hora == ahora for registro in reserva.auditorias)


def test_cp13_1_alternativa_sistema_rechazo_sin_politica_y_reintento_exitoso(
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP13.1 — Alternativa por política no aceptada seguida de reintento válido (RF07, RF02)."""
    # 1. Preparación
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=2)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesa = Mesa(
        numero_mesa=3,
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
        id_cliente="CLI-S05-02",
        nombre_completo="Felipe Arango",
        telefono="+57 318 555 7788",
        correo_electronico="felipe.arango@correo.com",
        strikes=[],
    )

    # 2. Llamada (intento 1 sin aceptar política -> debe fallar sin alterar el sistema)
    with pytest.raises(ValueError):
        reserva_controller.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=fecha_hora_reserva,
            personas=4,
            acepta_politica=False,
            ahora=ahora,
        )

    # Punto de verificación intermedio: la mesa sigue libre y el cliente no tiene reservas
    assert mesa in reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_reserva,
        personas=4,
    )
    assert len(cliente.reservas) == 0

    # Intento 2 aceptando explícitamente la política
    reserva = reserva_controller.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa,
        fecha_hora=fecha_hora_reserva,
        personas=4,
        acepta_politica=True,
        ahora=ahora,
    )

    # 3. Aserción (confirmación íntegra tras el reintento)
    assert reserva.estado == EstadoReserva.CONFIRMADA
    assert UUID(reserva.uuid).version == 4
    assert reserva in cliente.reservas
    assert mesa not in reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_reserva,
        personas=4,
    )
    assert len(reserva.auditorias) >= 1