# MCP Leads — B2B Lead Generation MCP Server

![Python](https://img.shields.io/badge/Python_3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-Model_Context_Protocol-CC785C?style=flat-square&logo=anthropic&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-2EAD33?style=flat-square&logo=playwright&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?style=flat-square&logo=pandas&logoColor=white)
![BeautifulSoup](https://img.shields.io/badge/BeautifulSoup-4B8BBE?style=flat-square&logo=python&logoColor=white)
![Claude Desktop](https://img.shields.io/badge/Claude_Desktop-D97757?style=flat-square&logo=anthropic&logoColor=white)

> **MCP server** — lets Claude Desktop (or any MCP client) scrape B2B leads from Google Maps and business directories, then filter, deduplicate and export them to CSV / Excel / JSON.

---

<details open>
<summary><h2>🇺🇸 English</h2></summary>

### Architecture

```mermaid
flowchart LR
    subgraph Client["MCP Client"]
        C["Claude Desktop / MCP client"]
    end

    subgraph Server["MCP Server (server.py)"]
        T["stdio transport"]
        R["Tool registry — list_tools / call_tool"]
        S["_session_leads (in-memory state)"]
    end

    subgraph Scrapers["tools/"]
        GM["google_maps.py — Playwright / Chromium"]
        DIR["directorios.py — httpx + BeautifulSoup"]
    end

    subgraph Utils["utils/"]
        F["filters.py — filter / enrich / clean"]
        E["export.py — CSV / Excel / JSON + dedupe"]
    end

    subgraph Sources["External sources"]
        MAPS["Google Maps"]
        YP["Yellow Pages / directories (CO·MX·AR·CL·PE)"]
    end

    OUT["~/Documents/MCP-Outputs/mcp-leads/YYYY-MM-DD/"]

    C <-->|"JSON-RPC over stdio"| T
    T --> R
    R <--> S
    R --> GM & DIR & F & E
    GM --> MAPS
    DIR --> YP
    E --> OUT
```

---

### Features

- **Google Maps scraping** — `scrape_google_maps` drives a headless Chromium (Playwright), scrolls the results feed and extracts name, category, address, phone, website, rating and review count for each business.
- **Directory scraping** — `scrape_directorios` fetches Yellow-Pages-style directories per country (Colombia, Mexico, Argentina, Chile, Peru) via `httpx` + BeautifulSoup, with a configurable generic-directory scraper for arbitrary sites.
- **Chainable in-memory session** — leads live in a shared `_session_leads` list, so scrape → filter → deduplicate → export runs as a single fluent pipeline across tool calls.
- **Rich filtering** — filter by minimum rating, industry/category, location, or require email / phone / website presence.
- **Deduplication** — remove repeats by a key field (`phone`, `email` or `name`).
- **Multi-format export** — write CSV, formatted Excel (auto-sized columns via openpyxl) or JSON to a dated folder under `~/Documents/MCP-Outputs/`.
- **Lead enrichment** — phones are normalized to digits, emails validated/lowercased, names title-cased on ingest.
- **Session introspection** — `session_status` shows the current count and source breakdown; `clear_session` resets state.
- **Fault-tolerant tools** — every tool returns descriptive text (never raises), so the client always gets a readable result.

---

### Quick Start

```bash
# 1. Clone
git clone https://github.com/cdgutierrez6/mcp-leads.git
cd mcp-leads

# 2a. Automated setup (Windows) — creates venv, installs deps + Chromium
setup.bat

# 2b. Manual setup (any OS)
python -m venv venv
# Windows:  venv\Scripts\activate
# macOS/Linux:  source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium

# 3. Run the server (stdio — normally launched by the MCP client)
python server.py
```

**Connect from Claude Desktop** — add this to `claude_desktop_config.json`
(`%AppData%\Claude\claude_desktop_config.json` on Windows):

```json
{
  "mcpServers": {
    "mcp-leads": {
      "command": "C:\\path\\to\\mcp-leads\\venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\mcp-leads\\server.py"]
    }
  }
}
```

Then, in a Claude chat:

```
Scrape 30 restaurants in Bogotá from Google Maps, keep the ones
rated above 4.0 with a phone number, remove duplicates and export to Excel.
```

---

### Project Structure

```
mcp-leads/
├── server.py            # MCP entry point — registers tools, holds session state
├── scraper.py           # Standalone scraping helpers (CLI-style utilities)
├── requirements.txt     # Python dependencies
├── setup.bat            # Windows installer (venv + deps + Chromium)
├── tools/
│   ├── google_maps.py   # Playwright/Chromium Google Maps scraper
│   └── directorios.py   # httpx + BeautifulSoup directory scraper (5 countries)
├── utils/
│   ├── export.py        # CSV / Excel / JSON export + deduplication
│   └── filters.py       # Filtering, cleaning and lead enrichment
├── CLAUDE.md            # Project guide for Claude Code
└── openspec/            # OpenSpec change-management config
# Output → ~/Documents/MCP-Outputs/mcp-leads/YYYY-MM-DD/  (auto-created)
```

---

### API Reference

MCP tools exposed by the server:

| Tool | Description |
|------|-------------|
| `scrape_google_maps` | Scrape businesses from Google Maps (name, category, address, phone, website, rating). Args: `query`, `location`, `max_results`, `append_session`. |
| `scrape_directorios` | Scrape Yellow-Pages-style directories by country (name, phone, address, category). Args: `query`, `location`, `country`, `max_pages`, `append_session`. |
| `filter_leads` | Filter the session leads by `min_rating`, `industries`, `locations`, and require `has_email` / `has_phone` / `has_website`. |
| `deduplicate_leads` | Remove duplicates from the session by a key field (`phone`, `email`, `name`). |
| `export_leads` | Export the session leads to `csv`, `excel` or `json`; returns the file path. |
| `session_status` | Show how many leads are in session, a source breakdown and a preview of the first 5. |
| `clear_session` | Clear all leads from the current session. |

---

### Tech Stack

- **Python 3.10+** — language and async runtime (`asyncio`).
- **MCP Python SDK (`mcp`)** — Model Context Protocol server over `stdio_server` (stdin/stdout JSON-RPC).
- **Playwright** — headless Chromium automation for the Google Maps scraper.
- **httpx** — async HTTP client for directory scraping.
- **BeautifulSoup4 + lxml** — HTML parsing of directory listings.
- **pandas + openpyxl** — DataFrame handling and formatted Excel/CSV export.
- **fake-useragent / python-dotenv** — user-agent rotation and optional config loading.

---

### Author

**Cristian Daniel Gutiérrez S.** — Solutions Architect | Full-Stack Engineer

[LinkedIn](https://www.linkedin.com/in/cristian-daniel-guti%C3%A9rrez-segura) · [Portfolio](https://portafolio-frontend-wheat.vercel.app) · [cdgutierrez6@gmail.com](mailto:cdgutierrez6@gmail.com)

</details>

---

<details>
<summary><h2>🇨🇴 Español</h2></summary>

### Arquitectura

```mermaid
flowchart LR
    subgraph Client["Cliente MCP"]
        C["Claude Desktop / cliente MCP"]
    end

    subgraph Server["Servidor MCP (server.py)"]
        T["transporte stdio"]
        R["Registro de tools — list_tools / call_tool"]
        S["_session_leads (estado en memoria)"]
    end

    subgraph Scrapers["tools/"]
        GM["google_maps.py — Playwright / Chromium"]
        DIR["directorios.py — httpx + BeautifulSoup"]
    end

    subgraph Utils["utils/"]
        F["filters.py — filtrar / enriquecer / limpiar"]
        E["export.py — CSV / Excel / JSON + dedupe"]
    end

    subgraph Sources["Fuentes externas"]
        MAPS["Google Maps"]
        YP["Páginas Amarillas / directorios (CO·MX·AR·CL·PE)"]
    end

    OUT["~/Documents/MCP-Outputs/mcp-leads/AAAA-MM-DD/"]

    C <-->|"JSON-RPC sobre stdio"| T
    T --> R
    R <--> S
    R --> GM & DIR & F & E
    GM --> MAPS
    DIR --> YP
    E --> OUT
```

---

### Características

- **Scraping de Google Maps** — `scrape_google_maps` maneja un Chromium headless (Playwright), hace scroll del feed de resultados y extrae nombre, categoría, dirección, teléfono, website, rating y número de reseñas de cada negocio.
- **Scraping de directorios** — `scrape_directorios` raspa directorios tipo Páginas Amarillas por país (Colombia, México, Argentina, Chile, Perú) con `httpx` + BeautifulSoup, más un scraper genérico configurable para cualquier sitio.
- **Sesión encadenable en memoria** — los leads viven en una lista compartida `_session_leads`, así que scrape → filtrar → deduplicar → exportar corre como un pipeline fluido entre llamadas.
- **Filtrado avanzado** — filtra por rating mínimo, industria/categoría, ubicación, o exige presencia de email / teléfono / website.
- **Deduplicación** — elimina repetidos por un campo clave (`phone`, `email` o `name`).
- **Exportación multi-formato** — escribe CSV, Excel con formato (columnas auto-ajustadas con openpyxl) o JSON en una carpeta por fecha dentro de `~/Documents/MCP-Outputs/`.
- **Enriquecimiento de leads** — los teléfonos se normalizan a dígitos, los emails se validan/pasan a minúscula y los nombres a formato título al ingresar.
- **Introspección de sesión** — `session_status` muestra el conteo actual y el desglose por fuente; `clear_session` reinicia el estado.
- **Tools tolerantes a fallos** — cada tool retorna texto descriptivo (nunca lanza excepción), de modo que el cliente siempre recibe un resultado legible.

---

### Inicio Rápido

```bash
# 1. Clonar
git clone https://github.com/cdgutierrez6/mcp-leads.git
cd mcp-leads

# 2a. Setup automático (Windows) — crea venv, instala deps + Chromium
setup.bat

# 2b. Setup manual (cualquier SO)
python -m venv venv
# Windows:  venv\Scripts\activate
# macOS/Linux:  source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium

# 3. Correr el servidor (stdio — normalmente lo lanza el cliente MCP)
python server.py
```

**Conectar desde Claude Desktop** — agrega esto a `claude_desktop_config.json`
(`%AppData%\Claude\claude_desktop_config.json` en Windows):

```json
{
  "mcpServers": {
    "mcp-leads": {
      "command": "C:\\ruta\\a\\mcp-leads\\venv\\Scripts\\python.exe",
      "args": ["C:\\ruta\\a\\mcp-leads\\server.py"]
    }
  }
}
```

Luego, en un chat de Claude:

```
Raspa 30 restaurantes en Bogotá de Google Maps, deja los que tengan
rating mayor a 4.0 y teléfono, elimina duplicados y expórtalos a Excel.
```

---

### Estructura del Proyecto

```
mcp-leads/
├── server.py            # Entry point MCP — registra tools, mantiene el estado de sesión
├── scraper.py           # Utilidades de scraping independientes (estilo CLI)
├── requirements.txt     # Dependencias de Python
├── setup.bat            # Instalador Windows (venv + deps + Chromium)
├── tools/
│   ├── google_maps.py   # Scraper de Google Maps (Playwright/Chromium)
│   └── directorios.py   # Scraper de directorios httpx + BeautifulSoup (5 países)
├── utils/
│   ├── export.py        # Exportación CSV / Excel / JSON + deduplicación
│   └── filters.py       # Filtrado, limpieza y enriquecimiento de leads
├── CLAUDE.md            # Guía del proyecto para Claude Code
└── openspec/            # Configuración de gestión de cambios OpenSpec
# Salida → ~/Documents/MCP-Outputs/mcp-leads/AAAA-MM-DD/  (se crea sola)
```

---

### Referencia de API

Tools MCP expuestas por el servidor:

| Tool | Descripción |
|------|-------------|
| `scrape_google_maps` | Raspa negocios de Google Maps (nombre, categoría, dirección, teléfono, website, rating). Args: `query`, `location`, `max_results`, `append_session`. |
| `scrape_directorios` | Raspa directorios tipo Páginas Amarillas por país (nombre, teléfono, dirección, categoría). Args: `query`, `location`, `country`, `max_pages`, `append_session`. |
| `filter_leads` | Filtra los leads en sesión por `min_rating`, `industries`, `locations` y exige `has_email` / `has_phone` / `has_website`. |
| `deduplicate_leads` | Elimina duplicados de la sesión por un campo clave (`phone`, `email`, `name`). |
| `export_leads` | Exporta los leads de la sesión a `csv`, `excel` o `json`; retorna la ruta del archivo. |
| `session_status` | Muestra cuántos leads hay en sesión, el desglose por fuente y una vista previa de los primeros 5. |
| `clear_session` | Limpia todos los leads de la sesión actual. |

---

### Tecnologías

- **Python 3.10+** — lenguaje y runtime asíncrono (`asyncio`).
- **MCP Python SDK (`mcp`)** — servidor de Model Context Protocol sobre `stdio_server` (JSON-RPC por stdin/stdout).
- **Playwright** — automatización de Chromium headless para el scraper de Google Maps.
- **httpx** — cliente HTTP async para el scraping de directorios.
- **BeautifulSoup4 + lxml** — parseo del HTML de los listados de directorios.
- **pandas + openpyxl** — manejo de DataFrames y exportación con formato a Excel/CSV.
- **fake-useragent / python-dotenv** — rotación de user-agent y carga opcional de configuración.

---

### Autor

**Cristian Daniel Gutiérrez S.** — Arquitecto de Soluciones | Ingeniero Full-Stack

[LinkedIn](https://www.linkedin.com/in/cristian-daniel-guti%C3%A9rrez-segura) · [Portafolio](https://portafolio-frontend-wheat.vercel.app) · [cdgutierrez6@gmail.com](mailto:cdgutierrez6@gmail.com)

</details>
