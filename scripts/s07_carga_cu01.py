"""Sesión 07 — Pruebas de Rendimiento y Esfuerzo para CU01-TERRA.

Cubre los dos casos definidos para la Sesión 07 (Parte A):
- CP7.1 (Carga y P95): Mezcla operacional de hora pico (45/35/10/10) evaluando P95 <= 15 s (RNF03).
- CP7.2 (Esfuerzo y resiliencia): 20 reconciliaciones simultáneas con correo caído/lento,
  verificando P95 <= 15 s y ausencia de corrupción en estado, strikes y auditoría (RNF03, RNF05).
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

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva
from tests.conftest import ServicioCorreoCaido, ServicioCorreoExitoso, ServicioCorreoLento


def _calcular_p95(muestras_segundos: list[float]) -> float:
    """Calcula el percentil 95 (método nearest-rank) de una lista no vacía de tiempos."""
    ordenadas = sorted(muestras_segundos)
    indice = math.ceil(0.95 * len(ordenadas)) - 1
    return ordenadas[max(0, indice)]


def test_cp7_1_carga_hora_pico_y_percentil_95_recepcion() -> None:
    """CP7.1 (RNF03, RF03, RF04, RF06, RF09, RF10): Mezcla 45/35/10/10 con P95 <= 15 s."""
    # 1. Preparación: 40 reservas activas (mezcla de grupos estándar y grupos >= 6)
    fecha_base = datetime(2026, 12, 4, 19, 0)
    correo_exitoso = ServicioCorreoExitoso()
    politica = PoliticaDeReserva()
    hora_reserva = fecha_base + timedelta(hours=2)

    mesas = [
        Mesa(
            numero_mesa=i + 1,
            capacidad_minima=1,
            capacidad_maxima=8,
            estado_operativo="DISPONIBLE",
        )
        for i in range(40)
    ]
    area = AreaFisica(id_area="AREA-01", nombre_area="Salón Principal", mesas=mesas)

    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
    reservas = []
    clientes = []

    for i in range(40):
        personas = 6 if i % 4 == 0 else 4
        cliente = Cliente(
            id_cliente=f"CLI-701-{i:02d}",
            nombre_completo=f"Cliente Pico {i:02d}",
            telefono=f"300701{i:04d}",
            correo_electronico=f"pico{i:02d}@terra.test",
        )
        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesas[i],
            fecha_hora=hora_reserva,
            personas=personas,
            acepta_politica=True,
            ahora=fecha_base,
        )
        clientes.append(cliente)
        reservas.append(reserva)

    recepcion_ctrl = RecepcionController(
        politica=politica,
        servicio_correo=correo_exitoso,
        reservas=reservas,
    )

    tiempos_checkin: list[float] = []
    tiempos_reconciliacion: list[float] = []

    # 2. Llamada: 100 operaciones siguiendo el perfil operacional (45 / 35 / 10 / 10)
    # 2.1. 45 consultas en recepción por UUID, teléfono o nombre (RF09)
    for i in range(45):
        reserva_obj = reservas[i % 40]
        cliente_obj = clientes[i % 40]
        if i % 3 == 0:
            criterio = reserva_obj.uuid
        elif i % 3 == 1:
            criterio = cliente_obj.telefono
        else:
            criterio = cliente_obj.nombre_completo
        encontrada = recepcion_ctrl.buscar_reserva(criterio)
        assert encontrada is reserva_obj

    # 2.2. 35 procesos de check-in: 25 puntuales (CUMPLIDA) y 10 vencidos (CANCELADA_INASISTENCIA)
    reservas_vencidas = []
    for i in range(35):
        reserva_obj = reservas[i]
        if i < 25:
            hora_llegada = hora_reserva + timedelta(minutes=10)
        else:
            # Supera tanto la tolerancia estándar (15 min) como la de grupo grande (20 min)
            hora_llegada = hora_reserva + timedelta(minutes=21)

        inicio = time.perf_counter()
        ok = recepcion_ctrl.procesar_check_in(reserva=reserva_obj, ahora=hora_llegada)
        tiempos_checkin.append(time.perf_counter() - inicio)

        if i < 25:
            assert ok is True
            assert reserva_obj.estado == EstadoReserva.CUMPLIDA
        else:
            assert ok is False
            assert reserva_obj.estado == EstadoReserva.CANCELADA_INASISTENCIA
            reservas_vencidas.append((reserva_obj, clientes[i]))

    # 2.3. 10 reconciliaciones dentro de la ventana de 15 min pos-vencimiento (RF10)
    hora_reconciliacion = hora_reserva + timedelta(minutes=28)
    for reserva_obj, cliente_obj in reservas_vencidas:
        inicio = time.perf_counter()
        reconciliada = recepcion_ctrl.reconciliar_asistencia(
            reserva=reserva_obj,
            motivo_demora="Retraso en hora pico",
            ahora=hora_reconciliacion,
        )
        tiempos_reconciliacion.append(time.perf_counter() - inicio)

        assert reconciliada is True
        assert reserva_obj.estado == EstadoReserva.RECONCILIADA
        assert cliente_obj.contar_strikes_activos(hora_reconciliacion) == 0

    # 2.4. 10 operaciones de ajuste de capacidad y cancelación administrativa (RF11, RF14)
    hora_admin = hora_reserva + timedelta(minutes=5)
    for i in range(35, 40):
        recepcion_ctrl.ajustar_capacidad(reserva=reservas[i], area=area, personas_extra=2)
        recepcion_ctrl.cancelar_admin(
            reserva=reservas[i],
            motivo="Ajuste operativo en recepción",
            ahora=hora_admin,
        )
        assert reservas[i].estado == EstadoReserva.CANCELADA_ADMIN
        assert clientes[i].contar_strikes_activos(hora_admin) == 0

    # 3. Aserción: verificación de P95 <= 15 s y auditoría completa
    assert len(tiempos_checkin) == 35
    assert len(tiempos_reconciliacion) == 10
    assert _calcular_p95(tiempos_checkin) <= 15.0
    assert _calcular_p95(tiempos_reconciliacion) <= 15.0
    assert all(len(r.auditorias) >= 2 for r in reservas)


def test_cp7_2_esfuerzo_reconciliaciones_simultaneas_con_correo_degradado() -> None:
    """CP7.2 (RNF03, RNF05, RF06, RF10): 20 reconciliaciones concurrentes con correo caído/lento."""
    # 1. Preparación: 20 reservas vencidas por inasistencia con 1 strike activo cada una
    fecha_base = datetime(2026, 12, 4, 19, 0)
    correo_caido = ServicioCorreoCaido()
    correo_lento = ServicioCorreoLento()
    politica = PoliticaDeReserva()
    hora_reserva = fecha_base + timedelta(hours=2)
    hora_vencimiento = hora_reserva + timedelta(minutes=16)
    hora_reconciliacion = hora_reserva + timedelta(minutes=25)

    mesas = [
        Mesa(
            numero_mesa=i + 1,
            capacidad_minima=1,
            capacidad_maxima=4,
            estado_operativo="DISPONIBLE",
        )
        for i in range(20)
    ]

    reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_caido)
    recepcion_caido = RecepcionController(politica=politica, servicio_correo=correo_caido)
    recepcion_lento = RecepcionController(politica=politica, servicio_correo=correo_lento)

    escenarios = []
    for i in range(20):
        cliente = Cliente(
            id_cliente=f"CLI-702-{i:02d}",
            nombre_completo=f"Cliente Esfuerzo {i:02d}",
            telefono=f"300702{i:04d}",
            correo_electronico=f"esfuerzo{i:02d}@terra.test",
        )
        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesas[i],
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base,
        )
        assert recepcion_caido.procesar_check_in(reserva=reserva, ahora=hora_vencimiento) is False
        assert reserva.estado == EstadoReserva.CANCELADA_INASISTENCIA
        assert cliente.contar_strikes_activos(hora_vencimiento) == 1

        controlador = recepcion_caido if i < 10 else recepcion_lento
        escenarios.append((controlador, reserva, cliente, mesas[i], len(reserva.auditorias)))

    # 2. Llamada: 20 reconciliaciones simultáneas bajo falla y lentitud de ServicioCorreo
    def _ejecutar_reconciliacion(item):
        controlador, reserva_obj, _, _, _ = item
        inicio = time.perf_counter()
        resultado = controlador.reconciliar_asistencia(
            reserva=reserva_obj,
            motivo_demora="Congestión en acceso principal",
            ahora=hora_reconciliacion,
        )
        duracion = time.perf_counter() - inicio
        return resultado, duracion

    with ThreadPoolExecutor(max_workers=20) as pool:
        resultados = list(pool.map(_ejecutar_reconciliacion, escenarios))

    # 3. Aserción: 0 abortos, 0 corrupción, strikes revertidos y P95 <= 15 s
    tiempos = [duracion for _, duracion in resultados]
    assert all(ok is True for ok, _ in resultados)
    assert _calcular_p95(tiempos) <= 15.0

    for _, reserva_obj, cliente_obj, mesa_obj, auditorias_previas in escenarios:
        assert reserva_obj.estado == EstadoReserva.RECONCILIADA
        assert mesa_obj.esta_disponible(hora_reserva, 4) is False
        assert cliente_obj.contar_strikes_activos(hora_reconciliacion) == 0
        assert len(reserva_obj.auditorias) == auditorias_previas + 1


if __name__ == "__main__":
    test_cp7_1_carga_hora_pico_y_percentil_95_recepcion()
    test_cp7_2_esfuerzo_reconciliaciones_simultaneas_con_correo_degradado()
    print("S07 CU01: pruebas de carga y esfuerzo ejecutadas exitosamente.")