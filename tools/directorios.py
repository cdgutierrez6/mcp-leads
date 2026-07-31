"""
Scraper genérico de directorios de empresas.
Soporta: Páginas Amarillas, Kompass, InfoNegocio y sitios con estructura similar.
"""
import asyncio
import re
from playwright.async_api import async_playwright, Page
import httpx
from bs4 import BeautifulSoup


# ─── Páginas Amarillas (genérico por país) ────────────────────────────────────

AMARILLAS_URLS = {
    "colombia": "https://www.paginasamarillas.com.co",
    "mexico":   "https://www.seccionamarilla.com.mx",
    "argentina": "https://www.paginasamarillas.com.ar",
    "chile":    "https://www.amarillas.cl",
    "peru":     "https://www.paginasamarillas.com.pe",
}


async def _scrape_amarillas_page(session: httpx.AsyncClient, url: str) -> list[dict]:
    """Extrae los leads de una página de resultados de Páginas Amarillas."""
    leads = []
    try:
        resp = await session.get(url, timeout=15)
        soup = BeautifulSoup(resp.text, "lxml")

        # Los listados tienen clase variable por país, buscamos patrones comunes
        cards = soup.select(".listingBox, .item-list, .business-card, article.listing")

        for card in cards:
            lead = {"source": "paginas_amarillas"}

            # Nombre
            name_el = card.select_one("h2, h3, .business-name, .nombre")
            if name_el:
                lead["name"] = name_el.get_text(strip=True)

            # Teléfono
            phone_el = card.select_one(".phone, .telefono, [class*='phone'], [class*='tel']")
            if phone_el:
                lead["phone"] = re.sub(r"\s+", " ", phone_el.get_text(strip=True))

            # Dirección
            addr_el = card.select_one(".address, .direccion, [class*='address']")
            if addr_el:
                lead["address"] = addr_el.get_text(strip=True)

            # Categoría
            cat_el = card.select_one(".category, .categoria, .rubro")
            if cat_el:
                lead["category"] = cat_el.get_text(strip=True)

            # Website
            web_el = card.select_one("a[href*='http']:not([href*='paginasamarillas'])")
            if web_el:
                lead["website"] = web_el.get("href", "")

            if lead.get("name"):
                leads.append(lead)

    except Exception as e:
        leads.append({"source": "paginas_amarillas", "error": str(e), "url": url})

    return leads


async def scrape_directorios(
    query: str,
    location: str = "",
    country: str = "colombia",
    max_pages: int = 3,
) -> list[dict]:
    """
    Raspa directorios de empresas por país.

    Args:
        query: Tipo de negocio (ej. "abogados", "restaurantes")
        location: Ciudad (ej. "Bogotá", "Medellín")
        country: País del directorio
        max_pages: Número de páginas a raspar

    Returns:
        Lista de leads
    """
    base_url = AMARILLAS_URLS.get(country.lower(), AMARILLAS_URLS["colombia"])
    leads = []

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "es-ES,es;q=0.9",
    }

    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as session:
        for page_num in range(1, max_pages + 1):
            # Construir URL de búsqueda (estructura genérica)
            search_url = (
                f"{base_url}/busqueda/{query.replace(' ', '-')}"
                f"/{location.replace(' ', '-')}"
                f"?page={page_num}"
            )

            page_leads = await _scrape_amarillas_page(session, search_url)
            leads.extend(page_leads)

            if not page_leads:
                break  # No hay más resultados

            await asyncio.sleep(1.5)  # Rate limiting

    return leads


# ─── Scraper genérico para cualquier directorio ───────────────────────────────

async def scrape_custom_directory(
    url: str,
    card_selector: str,
    field_selectors: dict,
    max_pages: int = 5,
    next_page_selector: str = "a.next, a[rel='next'], .pagination .next",
) -> list[dict]:
    """
    Scraper configurable para cualquier directorio web.

    Args:
        url: URL inicial del directorio
        card_selector: Selector CSS de cada tarjeta/listado
        field_selectors: Dict mapeando campo -> selector CSS
                         Ej: {"name": "h2.title", "phone": ".tel", "email": "a[href^='mailto']"}
        max_pages: Páginas máximas a raspar
        next_page_selector: Selector del botón "siguiente página"
    """
    leads = []
    current_url = url

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = await context.new_page()

        for page_num in range(max_pages):
            await page.goto(current_url, wait_until="domcontentloaded", timeout=15000)
            await asyncio.sleep(1.5)

            content = await page.content()
            soup = BeautifulSoup(content, "lxml")

            cards = soup.select(card_selector)
            if not cards:
                break

            for card in cards:
                lead = {"source": url, "page": page_num + 1}

                for field, selector in field_selectors.items():
                    try:
                        el = card.select_one(selector)
                        if el:
                            if field == "email" and el.get("href", "").startswith("mailto:"):
                                lead[field] = el["href"].replace("mailto:", "").split("?")[0]
                            elif field == "website" and el.get("href"):
                                lead[field] = el["href"]
                            else:
                                lead[field] = el.get_text(strip=True)
                    except Exception:
                        pass

                if any(lead.get(f) for f in ["name", "phone", "email"]):
                    leads.append(lead)

            # Siguiente página
            try:
                next_el = await page.query_selector(next_page_selector)
                if next_el:
                    next_href = await next_el.get_attribute("href")
                    if next_href:
                        current_url = next_href if next_href.startswith("http") else url + next_href
                    else:
                        break
                else:
                    break
            except Exception:
                break

            await asyncio.sleep(1.5)

        await browser.close()

    return leads


def run_directorios_scraper(
    query: str,
    location: str = "",
    country: str = "colombia",
    max_pages: int = 3,
) -> list[dict]:
    """Wrapper síncrono."""
    return asyncio.run(scrape_directorios(query, location, country, max_pages))
