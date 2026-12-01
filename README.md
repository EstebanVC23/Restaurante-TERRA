# Restaurante TERRA — MVP Desechable (IS714 · Unidad IV)

Arquitectura base acordada para el trabajo en paralelo sobre **CU03-TERRA** (Juan David Blandón) y **CU01-TERRA** (Esteban Vásquez Castañeda).

## Regla de secuencia (Rúbrica IS714)
1. **Pruebas antes de construir (30 %):** Escribir y congelar `tests/cu03/` y `tests/cu01/` antes de implementar `src/terra/`. Verificar ejecución en **rojo** (`pytest`).
2. **Construcción con agente (15 %):** Implementar `src/terra/` con OpenCode (modos Plan y Build) respetando el diseño GRASP de la Unidad III.
3. **Validación (15 %):** Ejecutar `tests/` **sin modificar las pruebas** y analizar cada falla real.
4. **Rendimiento y caja blanca (15 %):** Ejecutar `scripts/s07_carga_*.py` (P95) y `pytest --cov=terra --cov-branch --cov-report=term-missing`.

## Convención de numeración
- `CU03-TERRA` (Juan David): `CP01` a `CP49` en `tests/cu03/`
- `CU01-TERRA` (Esteban): `CP50` a `CP99` en `tests/cu01/`

## Comandos rápidos
```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install pytest pytest-cov
pytest
```
