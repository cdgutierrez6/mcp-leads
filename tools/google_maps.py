"""
Scraper de Google Maps usando Playwright.
Extrae: nombre, categoría, dirección, teléfono, website, rating, reviews.
"""
import asyncio
import re
from playwright.async_api import async_playwright, Page


async def _scroll_results(page: Page, max_results: int):
    """Hace scroll en el panel de resultados hasta llegar a max_results."""
    panel_selector = 'div[role="feed"]'
    await page.wait_for_selector(panel_selector, timeout=10000)

    previous_count = 0
    stall_attempts = 0

    while True:
        cards = await page.query_selector_all('a[href*="/maps/place/"]')
        current_count = len(cards)

        if current_count >= max_results:
            break
        if current_count == previous_count:
            stall_attempts += 1
            if stall_attempts >= 3:
                break
        else:
            stall_attempts = 0

        previous_count = current_count
        await page.evaluate(
            f'document.querySelector(\'{panel_selector}\').scrollBy(0, 800)'
        )
        await asyncio.sleep(1.2)


async def _extract_place_data(page: Page, url: str) -> dict:
    """Abre un lugar y extrae todos los datos disponibles."""
    await page.goto(url, wait_until="domcontentloaded", timeout=15000)
    await asyncio.sleep(1.5)

    data = {"source": "google_maps", "url": url}

    # Nombre
    try:
        el = await page.query_selector('h1.DUwDvf')
        if el:
            data["name"] = (await el.inner_text()).strip()
    except Exception:
        pass

    # Categoría
    try:
        el = await page.query_selector('button.DkEaL')
        if el:
            data["category"] = (await el.inner_text()).strip()
    except Exception:
        pass

    # Rating
    try:
        el = await page.query_selector('div.F7nice span[aria-hidden="true"]')
        if el:
            data["rating"] = (await el.inner_text()).strip()
    except Exception:
        pass

    # Cantidad de reviews
    try:
        el = await page.query_selector('div.F7nice span[aria-label*="reseña"]')
        if not el:
            el = await page.query_selector('div.F7nice span[aria-label*="review"]')
        if el:
            text = await el.get_attribute("aria-label")
            numbers = re.findall(r"[\d,\.]+", text or "")
            data["reviews"] = numbers[0].replace(",", "") if numbers else ""
    except Exception:
        pass

    # Dirección
    try:
        el = await page.query_selector('button[data-item-id="address"]')
        if el:
            data["address"] = (await el.inner_text()).strip()
    except Exception:
        pass

    # Teléfono
    try:
        els = await page.query_selector_all('button[data-tooltip="Copiar número de teléfono"]')
        if not els:
            els = await page.query_selector_all('button[data-item-id*="phone"]')
        for el in els:
            text = (await el.inner_text()).strip()
            if re.search(r"[\d\+\-\(\) ]{7,}", text):
                data["phone"] = text
                break
    except Exception:
        pass

    # Website
    try:
        el = await page.query_selector('a[data-item-id="authority"]')
        if el:
            data["website"] = await el.get_attribute("href")
    except Exception:
        pass

    # Email (a veces aparece en el website o en la descripción)
    data["email"] = ""  # Se enriquece después si se raspa el website

    return data


async def scrape_google_maps(
    query: str,
    location: str = "",
    max_results: int = 20,
    headless: bool = True,
) -> list[dict]:
    """
    Raspa resultados de Google Maps.

    Args:
        query: Término de búsqueda (ej. "restaurantes", "dentistas")
        location: Ciudad o zona (ej. "Bogotá", "CDMX")
        max_results: Máximo de resultados a extraer
        headless: Si False, abre el navegador visible (útil para debug)

    Returns:
        Lista de dicts con datos de cada negocio
    """
    search_term = f"{query} {location}".strip()
    search_url = f"https://www.google.com/maps/search/{search_term.replace(' ', '+')}"

    leads = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="es-ES",
        )
        page = await context.new_page()

        # Ir a Google Maps
        await page.goto(search_url, wait_until="networkidle", timeout=20000)
        await asyncio.sleep(2)

        # Aceptar cookies si aparece el dialogo
        try:
            btn = await page.query_selector('button[aria-label*="Aceptar"]')
            if not btn:
                btn = await page.query_selector('button:has-text("Accept")')
            if btn:
                await btn.click()
                await asyncio.sleep(1)
        except Exception:
            pass

        # Scroll para cargar más resultados
        await _scroll_results(page, max_results)

        # Obtener URLs de los lugares
        place_links = await page.query_selector_all('a[href*="/maps/place/"]')
        urls = []
        seen = set()
        for link in place_links:
            href = await link.get_attribute("href")
            if href and href not in seen:
                seen.add(href)
                urls.append(href)
                if len(urls) >= max_results:
                    break

        # Extraer datos de cada lugar
        for url in urls:
            try:
                data = await _extract_place_data(page, url)
                leads.append(data)
                await asyncio.sleep(0.8)  # Ser amables con Google
            except Exception as e:
                leads.append({"source": "google_maps", "url": url, "error": str(e)})

        await browser.close()

    return leads


def run_google_maps_scraper(
    query: str,
    location: str = "",
    max_results: int = 20,
    headless: bool = True,
) -> list[dict]:
    """Wrapper síncrono para usar desde el servidor MCP."""
    return asyncio.run(
        scrape_google_maps(query, location, max_results, headless)
    )
