"""Sesión 07 (Parte A) — Pruebas de rendimiento (carga, esfuerzo y P95) para CU03-TERRA.

Cobertura de la sesión (serie CP15):
- CP15: Prueba de carga con perfil operacional de hora pico midiendo percentil 95 (RNF01, RNF07).
- CP15.1: Prueba de esfuerzo bajo concurrencia extrema sobre una misma mesa sin sobreventa (RNF01, RF02).

Contrato base:
- Firmas en snake_case, reloj inyectado `ahora: datetime` (fixtures `fecha_base` y `correo_exitoso`).
- Medición con percentil 95 (no promedio): posición ceil(0.95 * n) sobre tiempos ordenados.
- Fase TDD en ROJO: `src/terra/` permanece vacío.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import math
from pathlib import Path
import sys
import time

_RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
for _ruta in (_RAIZ_PROYECTO, _RAIZ_PROYECTO / "src"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva
from tests.conftest import ServicioCorreoExitoso


def _calcular_percentil_95(tiempos: list[float]) -> float:
    """Calcula el percentil 95 ordenando la muestra y tomando ceil(0.95 * n)."""
    ordenados = sorted(tiempos)
    posicion = math.ceil(0.95 * len(ordenados)) - 1
    return ordenados[posicion]


def test_cp15_carga_con_perfil_operacional_y_percentil_95() -> None:
    """CP15 — Carga con mezcla real de operaciones (60% disponibilidad, 30% reserva, 10% reconsulta)."""
    # 1. Preparación (salón con 40 mesas disponibles para simular hora pico del restaurante)
    fecha_base = datetime(2026, 12, 4, 19, 0)
    correo_exitoso = ServicioCorreoExitoso()
    ahora = fecha_base
    fecha_hora_pico = fecha_base + timedelta(days=5)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesas = [
        Mesa(
            numero_mesa=numero,
            capacidad_minima=2,
            capacidad_maxima=6,
            estado_operativo="DISPONIBLE",
        )
        for numero in range(1, 41)
    ]
    area = AreaFisica(
        id_area="AREA-01",
        nombre_area="Salón principal",
        mesas=mesas,
    )

    tiempos_disponibilidad: list[float] = []
    tiempos_reserva: list[float] = []

    # 2. Llamada — 100 operaciones siguiendo el perfil operacional (60 consultas + 30 reservas + 10 reconsultas)
    for indice in range(60):
        inicio = time.perf_counter()
        reserva_controller.validar_disponibilidad(
            area=area,
            fecha_hora=fecha_hora_pico,
            personas=4,
        )
        tiempos_disponibilidad.append(time.perf_counter() - inicio)

    for indice in range(30):
        cliente = Cliente(
            id_cliente=f"CLI-S07-{indice + 1}",
            nombre_completo=f"Cliente Carga {indice + 1}",
            telefono=f"+57 310 000 {indice:04d}",
            correo_electronico=f"carga{indice + 1}@correo.com",
            strikes=[],
        )
        inicio = time.perf_counter()
        reserva = reserva_controller.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesas[indice],
            fecha_hora=fecha_hora_pico,
            personas=4,
            acepta_politica=True,
            ahora=ahora,
        )
        tiempos_reserva.append(time.perf_counter() - inicio)
        assert reserva.estado == EstadoReserva.CONFIRMADA

    for _ in range(10):
        inicio = time.perf_counter()
        reserva_controller.validar_disponibilidad(
            area=area,
            fecha_hora=fecha_hora_pico,
            personas=4,
        )
        tiempos_disponibilidad.append(time.perf_counter() - inicio)

    # 3. Aserción — Cumplimiento de umbrales con percentil 95 (RNF07 <= 3 s y RNF01 <= 10 s)
    p95_disponibilidad = _calcular_percentil_95(tiempos_disponibilidad)
    p95_reserva = _calcular_percentil_95(tiempos_reserva)

    assert p95_disponibilidad <= 3.0
    assert p95_reserva <= 10.0


def test_cp15_1_esfuerzo_concurrencia_extrema_sin_sobreventa_y_falla_suave() -> None:
    """CP15.1 — Esfuerzo: 20 clientes simultáneos sobre la misma mesa sin sobreventa (RNF01, RF02)."""
    # 1. Preparación (una única mesa disputada por 20 clientes en el mismo instante)
    fecha_base = datetime(2026, 12, 4, 19, 0)
    correo_exitoso = ServicioCorreoExitoso()
    ahora = fecha_base
    fecha_hora_pico = fecha_base + timedelta(days=5)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesa_unica = Mesa(
        numero_mesa=1,
        capacidad_minima=2,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    clientes = [
        Cliente(
            id_cliente=f"CLI-CONC-{indice + 1}",
            nombre_completo=f"Cliente Concurrente {indice + 1}",
            telefono=f"+57 320 111 {indice:04d}",
            correo_electronico=f"conc{indice + 1}@correo.com",
            strikes=[],
        )
        for indice in range(20)
    ]

    def intentar_reserva(cliente: Cliente) -> tuple[bool, float]:
        inicio = time.perf_counter()
        try:
            reserva = reserva_controller.crear_reserva_rapida(
                cliente=cliente,
                mesa=mesa_unica,
                fecha_hora=fecha_hora_pico,
                personas=4,
                acepta_politica=True,
                ahora=ahora,
            )
            return (reserva.estado == EstadoReserva.CONFIRMADA, time.perf_counter() - inicio)
        except ValueError:
            # Falla suave controlada: el rechazo de negocio no corrompe el sistema
            return (False, time.perf_counter() - inicio)

    # 2. Llamada — Ejecución concurrente simultánea
    with ThreadPoolExecutor(max_workers=20) as ejecutor:
        resultados = list(ejecutor.map(intentar_reserva, clientes))

    confirmadas = sum(1 for exito, _ in resultados if exito)
    rechazadas = sum(1 for exito, _ in resultados if not exito)
    tiempos = [duracion for _, duracion in resultados]

    # 3. Aserción — Exactamente 1 confirmación (0 sobreventas), 19 rechazos suaves y P95 <= 10 s
    assert confirmadas == 1
    assert rechazadas == 19
    assert _calcular_percentil_95(tiempos) <= 10.0


if __name__ == "__main__":
    test_cp15_carga_con_perfil_operacional_y_percentil_95()
    test_cp15_1_esfuerzo_concurrencia_extrema_sin_sobreventa_y_falla_suave()
    print("S07 CU03: pruebas de carga y esfuerzo ejecutadas exitosamente.")