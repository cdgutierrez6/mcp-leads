# MCP Leads Server — CLAUDE.md

## Descripción del Proyecto
Servidor MCP (Model Context Protocol) para generación y exportación de leads B2B. Permite a Claude Desktop o cualquier cliente MCP scrappear negocios de Google Maps y directorios de empresas, filtrar, deduplicar y exportar a CSV/Excel/JSON.

## Stack
| Capa | Tecnología |
|------|-----------|
| Protocolo | MCP (Model Context Protocol) — `mcp` Python SDK |
| Lenguaje | Python 3.10+ |
| Runtime | stdio_server (conexión por stdin/stdout) |
| Export | pandas / openpyxl (Excel), csv (stdlib) |
| Scraping | Playwright o requests + BeautifulSoup (ver tools/) |

## Estructura
```
mcp-leads/
├── server.py           # Entry point — registra las tools MCP
├── tools/
│   ├── google_maps.py  # Scraper de Google Maps
│   └── directorios.py  # Scraper de directorios de empresas
├── utils/
│   ├── export.py       # CSV, Excel, JSON export + deduplicación
│   └── filters.py      # Filtrado y enriquecimiento de leads
├── requirements.txt
└── setup.bat           # Script de instalación en Windows
```

## Herramientas MCP disponibles
| Tool | Descripción |
|------|-------------|
| `scrape_google_maps` | Extrae negocios de Google Maps (nombre, categoría, dirección, teléfono, website, rating) |
| `scrape_directorios` | Scrappea directorios de empresas por país/industria |
| `filter_leads` | Filtra leads por campo/valor |
| `export_leads` | Exporta a CSV, Excel o JSON |
| `deduplicate_leads` | Elimina duplicados por campo clave |

## Sesión en memoria
Los leads se almacenan en `_session_leads` (lista en memoria) durante la sesión. Las tools se encadenan: scrape → filter → deduplicate → export.

## Comandos
```bash
# Setup (Windows)
setup.bat

# Instalar dependencias manualmente
pip install -r requirements.txt

# Correr el servidor
python server.py

# En Claude Desktop (mcp config)
# command: python, args: ["C:/ruta/mcp-leads/server.py"]
```

## Variables de Entorno (.env — si aplica)
```
# No requeridas por defecto — los scrapers son públicos
# Si se integra Proxymesh u otro proxy:
PROXY_URL=http://...
```

## Convenciones
- Cada tool MCP retorna siempre `list[types.TextContent]` con JSON string
- Errores → retornar `{"error": "mensaje descriptivo"}` nunca levantar excepción
- `_session_leads` es el estado compartido — reset explícito solo si el usuario lo pide
- Scraping responsable — respetar robots.txt, rate limiting, no hacer requests masivos

## GitHub
Repo: `cdgutierrez6/mcp-leads` (crear si no existe)
Branch default: `main`

## Estado actual
v1.0 — funcional para uso con Claude Desktop.

## Reglas de trabajo
1. Nuevas tools → registrarlas en `list_tools()` con schema JSON completo
2. Scrapers → aislarlos en `tools/` y no mezclar con lógica de export
3. Tests manuales → describir el flujo en comentarios del PR
