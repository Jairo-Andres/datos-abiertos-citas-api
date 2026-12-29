"""Datos que se publican tal como vienen, pero con una advertencia para quien los lee.

Son valores que no se pueden confirmar ni descartar con la propia fuente; el detalle está en
docs/verificacion.md. Los errores evidentes no van aquí: se excluyen en etl/exclusiones.py.
"""

from datetime import date

# (dataset_id, especialidad, periodo) -> aviso
AVISOS = {
    ("dt6u-2gkm", "Psiquiatría", date(2026, 7, 1)):
        "Por verificar: 2 días de espera, frente a entre 36 y 44 en 2025 y 21 en el trimestre anterior. "
        "La fuente es coherente (1.650 días entre 960 citas), pero el cambio es inusual.",
}


def aviso(dataset_id: str | None, especialidad: str, periodo: date) -> str | None:
    return AVISOS.get((dataset_id, especialidad, periodo))
