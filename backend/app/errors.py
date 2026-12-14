"""Mensajes de validación en español para el 400 del contrato."""

from typing import Any

from fastapi.exceptions import RequestValidationError


def _plural(n: Any, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _expected(ctx: dict) -> str:
    # Pydantic da "'a', 'b' or 'c'"; se traduce el "or".
    return str(ctx.get("expected", "")).replace(" or ", " o ")


# Por tipo de error de Pydantic: (contexto del error) -> mensaje.
_MESSAGES = {
    "missing": lambda c: "es obligatorio",
    "string_type": lambda c: "debe ser texto",
    "string_too_short": lambda c: (
        "no puede estar vacío"
        if c.get("min_length") == 1
        else f"debe tener al menos {_plural(c.get('min_length'), 'carácter', 'caracteres')}"
    ),
    "string_too_long": lambda c: (
        f"debe tener como máximo {_plural(c.get('max_length'), 'carácter', 'caracteres')}"
    ),
    "int_type": lambda c: "debe ser un número entero",
    "int_parsing": lambda c: "debe ser un número entero",
    "int_from_float": lambda c: "debe ser un número entero",
    "float_type": lambda c: "debe ser un número",
    "float_parsing": lambda c: "debe ser un número",
    "bool_type": lambda c: "debe ser verdadero o falso",
    "bool_parsing": lambda c: "debe ser verdadero o falso",
    "greater_than_equal": lambda c: f"debe ser mayor o igual a {c.get('ge')}",
    "greater_than": lambda c: f"debe ser mayor a {c.get('gt')}",
    "less_than_equal": lambda c: f"debe ser menor o igual a {c.get('le')}",
    "less_than": lambda c: f"debe ser menor a {c.get('lt')}",
    "finite_number": lambda c: "debe ser un número finito",
    "literal_error": lambda c: f"debe ser {_expected(c)}",
    "enum": lambda c: f"debe ser {_expected(c)}",
    "json_invalid": lambda c: "el cuerpo no es un JSON válido",
    "model_attributes_type": lambda c: "el cuerpo debe ser un objeto JSON",
    "dict_type": lambda c: "el cuerpo debe ser un objeto JSON",
}


def _message(err: dict) -> str:
    ctx = err.get("ctx") or {}
    loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
    field = ".".join(loc)
    kind = err.get("type", "")

    if kind == "json_invalid":
        return _MESSAGES[kind](ctx)  # loc trae la posición del error en el JSON, no un campo
    if kind == "missing" and not field:
        return "falta el cuerpo de la solicitud"
    if kind in _MESSAGES:
        msg = _MESSAGES[kind](ctx)
    elif kind == "value_error" and loc and loc[-1] == "email":
        msg = "no es un email válido"
    else:
        msg = "valor inválido"
    return f"{field}: {msg}" if field else msg


def validation_message(exc: RequestValidationError) -> str:
    """Errores de Pydantic como 'campo: problema; ...' en español."""
    return "; ".join(_message(e) for e in exc.errors()) or "Datos inválidos"
