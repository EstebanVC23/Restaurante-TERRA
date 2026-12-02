"""Fixtures locales para las pruebas de CU01-TERRA."""

import pytest

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva


@pytest.fixture
def area_fisica() -> AreaFisica:
    mesa = Mesa(
        numero_mesa=1,
        capacidad_minima=1,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    return AreaFisica(
        id_area="AREA-01",
        nombre_area="Salón Principal",
        mesas=[mesa],
    )


@pytest.fixture
def cliente_sin_strikes() -> Cliente:
    return Cliente(
        id_cliente="CLI-S01-01",
        nombre_completo="Cliente Base CU01",
        telefono="3001110001",
        correo_electronico="base.cu01@terra.test",
        strikes=[],
    )


@pytest.fixture
def reserva_controller(correo_exitoso) -> ReservaController:
    return ReservaController(
        politica=PoliticaDeReserva(),
        servicio_correo=correo_exitoso,
    )


@pytest.fixture
def recepcion_controller(correo_exitoso) -> RecepcionController:
    return RecepcionController(
        politica=PoliticaDeReserva(),
        servicio_correo=correo_exitoso,
    )
