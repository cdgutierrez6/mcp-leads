"""
Utilidades de exportación: CSV, Excel, JSON
Estructura de carpetas: Documents/MCP-Outputs/[mcp-name]/[YYYY-MM-DD]/archivo
"""
import json
import os
from datetime import datetime
from pathlib import Path
import pandas as pd

# Carpeta raíz en Documentos del usuario — visible y organizada
_DOCS = Path.home() / "Documents" / "MCP-Outputs"
_MCP_NAME = "mcp-leads"  # Identificador de este servidor


def _output_dir() -> Path:
    """Retorna (y crea si no existe) la carpeta del día para este MCP."""
    today = datetime.now().strftime("%Y-%m-%d")
    folder = _DOCS / _MCP_NAME / today
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _timestamp() -> str:
    return datetime.now().strftime("%H%M%S")


def export_csv(leads: list[dict], filename: str = None) -> str:
    """Exporta leads a CSV y retorna la ruta del archivo."""
    if not leads:
        raise ValueError("No hay leads para exportar")

    folder = _output_dir()
    fname = filename or f"leads_{_timestamp()}.csv"
    if not fname.endswith(".csv"):
        fname += ".csv"
    path = folder / fname

    df = pd.DataFrame(leads)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return str(path)


def export_excel(leads: list[dict], filename: str = None) -> str:
    """Exporta leads a Excel con formato profesional."""
    if not leads:
        raise ValueError("No hay leads para exportar")

    folder = _output_dir()
    fname = filename or f"leads_{_timestamp()}.xlsx"
    if not fname.endswith(".xlsx"):
        fname += ".xlsx"
    path = folder / fname

    df = pd.DataFrame(leads)

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Leads")

        ws = writer.sheets["Leads"]
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 50)

    return str(path)


def export_json(leads: list[dict], filename: str = None) -> str:
    """Exporta leads a JSON."""
    folder = _output_dir()
    fname = filename or f"leads_{_timestamp()}.json"
    if not fname.endswith(".json"):
        fname += ".json"
    path = folder / fname

    with open(path, "w", encoding="utf-8") as f:
        json.dump(leads, f, ensure_ascii=False, indent=2)

    return str(path)


def deduplicate(leads: list[dict], key: str = "email") -> list[dict]:
    """Elimina duplicados por un campo clave."""
    seen = set()
    unique = []
    for lead in leads:
        val = lead.get(key, "").strip().lower()
        if val and val not in seen:
            seen.add(val)
            unique.append(lead)
        elif not val:
            unique.append(lead)  # Si no tiene el campo, lo incluye igual
    return unique
