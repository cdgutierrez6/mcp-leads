"""
MCP Leads Server — v1.0
Servidor MCP para generación y exportación de leads B2B.

Herramientas disponibles:
  - scrape_google_maps   : Raspa negocios de Google Maps
  - scrape_directorios   : Raspa directorios de empresas por país
  - filter_leads         : Filtra y limpia una lista de leads
  - export_leads         : Exporta leads a CSV, Excel o JSON
  - deduplicate_leads    : Elimina duplicados por campo
"""

import json
import asyncio
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types

# Se importan las CORRUTINAS async directamente (no los wrappers síncronos).
# call_tool ya corre dentro del event loop del servidor MCP, así que hacer
# asyncio.run() adentro (como hacían run_*_scraper) lanza
# "RuntimeError: asyncio.run() cannot be called from a running event loop"
# y las tools nunca funcionaban vía MCP. Se hace `await` directo.
from tools.google_maps import scrape_google_maps
from tools.directorios import scrape_directorios
from utils.export import export_csv, export_excel, export_json, deduplicate
from utils.filters import filter_leads, enrich_lead

# ─── Almacenamiento en sesión ─────────────────────────────────────────────────
# Guardamos los leads en memoria durante la sesión para poder encadenar operaciones
_session_leads: list[dict] = []

# ─── Servidor MCP ─────────────────────────────────────────────────────────────
app = Server("mcp-leads")


@app.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="scrape_google_maps",
            description=(
                "Raspa negocios de Google Maps. "
                "Extrae nombre, categoría, dirección, teléfono, website y rating. "
                "Los resultados se guardan en sesión para poder filtrarlos o exportarlos."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Tipo de negocio a buscar. Ej: 'restaurantes', 'dentistas', 'agencias inmobiliarias'",
                    },
                    "location": {
                        "type": "string",
                        "description": "Ciudad o zona. Ej: 'Bogotá', 'Medellín Colombia', 'CDMX'",
                        "default": "",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Máximo de negocios a extraer (recomendado: 20-50)",
                        "default": 20,
                    },
                    "append_session": {
                        "type": "boolean",
                        "description": "Si True, agrega a los leads ya en sesión. Si False, reemplaza.",
                        "default": False,
                    },
                },
                "required": ["query"],
            },
        ),
        types.Tool(
            name="scrape_directorios",
            description=(
                "Raspa directorios de empresas (Páginas Amarillas y similares) por país. "
                "Extrae nombre, teléfono, dirección y categoría."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Tipo de negocio. Ej: 'abogados', 'ferreterías'",
                    },
                    "location": {
                        "type": "string",
                        "description": "Ciudad. Ej: 'Bogotá', 'Cali'",
                        "default": "",
                    },
                    "country": {
                        "type": "string",
                        "description": "País: colombia, mexico, argentina, chile, peru",
                        "default": "colombia",
                    },
                    "max_pages": {
                        "type": "integer",
                        "description": "Páginas del directorio a raspar",
                        "default": 3,
                    },
                    "append_session": {
                        "type": "boolean",
                        "description": "Si True, agrega a los leads ya en sesión.",
                        "default": False,
                    },
                },
                "required": ["query"],
            },
        ),
        types.Tool(
            name="filter_leads",
            description=(
                "Filtra los leads en sesión según criterios: rating mínimo, industria, "
                "ubicación, o requerir email/teléfono/website. "
                "Reemplaza los leads en sesión con el resultado filtrado."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "min_rating": {
                        "type": "number",
                        "description": "Rating mínimo (0.0 - 5.0). Ej: 4.0",
                    },
                    "industries": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Categorías a incluir. Ej: ['restaurante', 'comida']",
                    },
                    "locations": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Ubicaciones a incluir. Ej: ['Bogotá', 'Chapinero']",
                    },
                    "has_email": {
                        "type": "boolean",
                        "description": "Solo leads con email válido",
                        "default": False,
                    },
                    "has_phone": {
                        "type": "boolean",
                        "description": "Solo leads con teléfono",
                        "default": False,
                    },
                    "has_website": {
                        "type": "boolean",
                        "description": "Solo leads con website",
                        "default": False,
                    },
                },
                "required": [],
            },
        ),
        types.Tool(
            name="deduplicate_leads",
            description="Elimina duplicados de los leads en sesión por un campo clave.",
            inputSchema={
                "type": "object",
                "properties": {
                    "key": {
                        "type": "string",
                        "description": "Campo para detectar duplicados: 'email', 'phone', 'name'",
                        "default": "phone",
                    }
                },
                "required": [],
            },
        ),
        types.Tool(
            name="export_leads",
            description=(
                "Exporta los leads de la sesión a un archivo. "
                "Formatos disponibles: csv, excel, json. "
                "Retorna la ruta del archivo generado."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "format": {
                        "type": "string",
                        "enum": ["csv", "excel", "json"],
                        "description": "Formato de exportación",
                        "default": "excel",
                    },
                    "filename": {
                        "type": "string",
                        "description": "Nombre del archivo (sin extensión). Opcional.",
                    },
                },
                "required": [],
            },
        ),
        types.Tool(
            name="session_status",
            description="Muestra cuántos leads hay en sesión y un resumen de los primeros 5.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        types.Tool(
            name="clear_session",
            description="Limpia todos los leads de la sesión actual.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    global _session_leads

    # ── scrape_google_maps ──────────────────────────────────────────────────
    if name == "scrape_google_maps":
        query = arguments["query"]
        location = arguments.get("location", "")
        max_results = arguments.get("max_results", 20)
        append = arguments.get("append_session", False)

        try:
            leads = await scrape_google_maps(query, location, max_results)
            leads = [enrich_lead(l) for l in leads]

            if append:
                _session_leads.extend(leads)
            else:
                _session_leads = leads

            return [types.TextContent(
                type="text",
                text=(
                    f"✅ Google Maps: extraídos {len(leads)} leads para '{query} {location}'.\n"
                    f"📦 Total en sesión: {len(_session_leads)}\n\n"
                    f"Primeros 3 resultados:\n"
                    + json.dumps(leads[:3], ensure_ascii=False, indent=2)
                ),
            )]
        except Exception as e:
            return [types.TextContent(type="text", text=f"❌ Error: {str(e)}")]

    # ── scrape_directorios ──────────────────────────────────────────────────
    elif name == "scrape_directorios":
        query = arguments["query"]
        location = arguments.get("location", "")
        country = arguments.get("country", "colombia")
        max_pages = arguments.get("max_pages", 3)
        append = arguments.get("append_session", False)

        try:
            leads = await scrape_directorios(query, location, country, max_pages)
            leads = [enrich_lead(l) for l in leads]

            if append:
                _session_leads.extend(leads)
            else:
                _session_leads = leads

            return [types.TextContent(
                type="text",
                text=(
                    f"✅ Directorios ({country}): extraídos {len(leads)} leads para '{query}'.\n"
                    f"📦 Total en sesión: {len(_session_leads)}\n\n"
                    f"Primeros 3 resultados:\n"
                    + json.dumps(leads[:3], ensure_ascii=False, indent=2)
                ),
            )]
        except Exception as e:
            return [types.TextContent(type="text", text=f"❌ Error: {str(e)}")]

    # ── filter_leads ────────────────────────────────────────────────────────
    elif name == "filter_leads":
        if not _session_leads:
            return [types.TextContent(type="text", text="⚠️ No hay leads en sesión. Usa scrape_google_maps o scrape_directorios primero.")]

        original_count = len(_session_leads)
        _session_leads = filter_leads(
            _session_leads,
            min_rating=arguments.get("min_rating"),
            industries=arguments.get("industries"),
            locations=arguments.get("locations"),
            has_email=arguments.get("has_email", False),
            has_phone=arguments.get("has_phone", False),
            has_website=arguments.get("has_website", False),
        )

        return [types.TextContent(
            type="text",
            text=(
                f"🔍 Filtro aplicado.\n"
                f"Antes: {original_count} leads → Después: {len(_session_leads)} leads\n"
                f"Eliminados: {original_count - len(_session_leads)}"
            ),
        )]

    # ── deduplicate_leads ───────────────────────────────────────────────────
    elif name == "deduplicate_leads":
        if not _session_leads:
            return [types.TextContent(type="text", text="⚠️ No hay leads en sesión.")]

        key = arguments.get("key", "phone")
        original_count = len(_session_leads)
        _session_leads = deduplicate(_session_leads, key)

        return [types.TextContent(
            type="text",
            text=(
                f"🧹 Deduplicación por '{key}'.\n"
                f"Antes: {original_count} → Después: {len(_session_leads)}\n"
                f"Duplicados eliminados: {original_count - len(_session_leads)}"
            ),
        )]

    # ── export_leads ────────────────────────────────────────────────────────
    elif name == "export_leads":
        if not _session_leads:
            return [types.TextContent(type="text", text="⚠️ No hay leads en sesión para exportar.")]

        fmt = arguments.get("format", "excel")
        fname = arguments.get("filename")
        if fname and not fname.endswith(("." + fmt, ".xlsx", ".csv", ".json")):
            ext = "xlsx" if fmt == "excel" else fmt
            fname = fname + "." + ext

        try:
            if fmt == "csv":
                path = export_csv(_session_leads, fname)
            elif fmt == "excel":
                path = export_excel(_session_leads, fname)
            else:
                path = export_json(_session_leads, fname)

            return [types.TextContent(
                type="text",
                text=(
                    f"✅ Exportados {len(_session_leads)} leads.\n"
                    f"📁 Archivo: {path}"
                ),
            )]
        except Exception as e:
            return [types.TextContent(type="text", text=f"❌ Error exportando: {str(e)}")]

    # ── session_status ──────────────────────────────────────────────────────
    elif name == "session_status":
        if not _session_leads:
            return [types.TextContent(type="text", text="📭 Sesión vacía. No hay leads cargados.")]

        summary = json.dumps(_session_leads[:5], ensure_ascii=False, indent=2)
        sources = {}
        for l in _session_leads:
            src = l.get("source", "desconocido")
            sources[src] = sources.get(src, 0) + 1

        return [types.TextContent(
            type="text",
            text=(
                f"📊 Leads en sesión: {len(_session_leads)}\n"
                f"Fuentes: {json.dumps(sources, ensure_ascii=False)}\n\n"
                f"Primeros 5:\n{summary}"
            ),
        )]

    # ── clear_session ───────────────────────────────────────────────────────
    elif name == "clear_session":
        count = len(_session_leads)
        _session_leads = []
        return [types.TextContent(type="text", text=f"🗑️ Sesión limpiada. Se eliminaron {count} leads.")]

    else:
        return [types.TextContent(type="text", text=f"❌ Herramienta desconocida: {name}")]


# ─── Punto de entrada ─────────────────────────────────────────────────────────

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
