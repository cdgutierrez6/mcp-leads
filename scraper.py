"""
scraper.py — Script standalone para n8n
Uso desde n8n (Execute Command node):
  python scraper.py --nicho "restaurantes" --ciudad "Bogota" --cantidad 30
  python scraper.py --nicho "abogados" --ciudad "Medellin" --cantidad 50 --fuente directorios

Retorna en stdout (JSON):
  {"status": "ok", "archivo": "C:/Users/.../leads_restaurantes_bogota.xlsx", "leads": 28}
  {"status": "error", "mensaje": "..."}
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

# ── Output folder ─────────────────────────────────────────────────────────────
OUTPUT_BASE = Path.home() / "Documents" / "MCP-Outputs" / "mcp-leads"


def _output_path(nicho: str, ciudad: str) -> Path:
    today = datetime.now().strftime("%Y-%m-%d")
    folder = OUTPUT_BASE / today
    folder.mkdir(parents=True, exist_ok=True)
    safe_nicho = nicho.replace(" ", "_").lower()
    safe_ciudad = ciudad.replace(" ", "_").lower()
    ts = datetime.now().strftime("%H%M%S")
    return folder / f"leads_{safe_nicho}_{safe_ciudad}_{ts}.xlsx"


def export_excel(leads: list[dict], path: Path) -> None:
    import pandas as pd
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    df = pd.DataFrame(leads)

    # Limpiar campos vacíos
    df = df.replace("", None)
    df = df.dropna(how="all")

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Leads")
        ws = writer.sheets["Leads"]

        # Header styling
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF", name="Arial")
            cell.fill = PatternFill("solid", start_color="1F3864")
            cell.alignment = Alignment(horizontal="center", vertical="center")

        # Autofit
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=0)
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 50)

        # Zebra rows
        for row in ws.iter_rows(min_row=2):
            if row[0].row % 2 == 0:
                for cell in row:
                    cell.fill = PatternFill("solid", start_color="DCE6F1")


async def scrape_google_maps_async(nicho: str, ciudad: str, cantidad: int) -> list[dict]:
    """Versión async del scraper de Google Maps."""
    from playwright.async_api import async_playwright
    import asyncio

    search_term = f"{nicho} {ciudad}".strip()
    search_url = f"https://www.google.com/maps/search/{search_term.replace(' ', '+')}"
    leads = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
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
        await page.goto(search_url, wait_until="domcontentloaded", timeout=25000)
        await asyncio.sleep(2)

        # Aceptar cookies
        try:
            for selector in ['button[aria-label*="Aceptar"]', 'button:has-text("Accept all")',
                              'button:has-text("Aceptar todo")']:
                btn = await page.query_selector(selector)
                if btn:
                    await btn.click()
                    await asyncio.sleep(1)
                    break
        except Exception:
            pass

        # Scroll para cargar resultados
        panel = 'div[role="feed"]'
        try:
            await page.wait_for_selector(panel, timeout=8000)
            prev = 0
            stall = 0
            while True:
                cards = await page.query_selector_all('a[href*="/maps/place/"]')
                curr = len(cards)
                if curr >= cantidad:
                    break
                if curr == prev:
                    stall += 1
                    if stall >= 3:
                        break
                else:
                    stall = 0
                prev = curr
                await page.evaluate(f'document.querySelector(\'{panel}\').scrollBy(0, 800)')
                await asyncio.sleep(1.2)
        except Exception:
            pass

        # Obtener URLs únicas
        links = await page.query_selector_all('a[href*="/maps/place/"]')
        urls = []
        seen = set()
        for link in links:
            href = await link.get_attribute("href")
            if href and href not in seen:
                seen.add(href)
                urls.append(href)
                if len(urls) >= cantidad:
                    break

        # Extraer datos de cada lugar
        for url in urls:
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=12000)
                await asyncio.sleep(1.2)
                lead = {"nicho": nicho, "ciudad": ciudad, "fuente": "Google Maps", "url": url}

                # Nombre
                el = await page.query_selector("h1.DUwDvf")
                if el:
                    lead["nombre"] = (await el.inner_text()).strip()

                # Categoría
                el = await page.query_selector("button.DkEaL")
                if el:
                    lead["categoria"] = (await el.inner_text()).strip()

                # Rating
                el = await page.query_selector('div.F7nice span[aria-hidden="true"]')
                if el:
                    lead["rating"] = (await el.inner_text()).strip()

                # Teléfono
                for sel in ['button[data-item-id*="phone"]', '[data-tooltip*="teléfono"]']:
                    el = await page.query_selector(sel)
                    if el:
                        txt = (await el.inner_text()).strip()
                        if any(c.isdigit() for c in txt):
                            lead["telefono"] = txt
                            break

                # Dirección
                el = await page.query_selector('button[data-item-id="address"]')
                if el:
                    lead["direccion"] = (await el.inner_text()).strip()

                # Website
                el = await page.query_selector('a[data-item-id="authority"]')
                if el:
                    lead["website"] = await el.get_attribute("href")

                if lead.get("nombre"):
                    leads.append(lead)

            except Exception:
                pass

            await asyncio.sleep(0.7)

        await browser.close()

    return leads


def scrape_directorios(nicho: str, ciudad: str, cantidad: int) -> list[dict]:
    """Scraper de directorios sin async."""
    import httpx
    from bs4 import BeautifulSoup

    base_url = "https://www.paginasamarillas.com.co"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept-Language": "es-ES,es;q=0.9",
    }
    leads = []
    max_pages = max(1, cantidad // 15)

    with httpx.Client(headers=headers, follow_redirects=True, timeout=15) as client:
        for pg in range(1, max_pages + 1):
            url = f"{base_url}/busqueda/{nicho.replace(' ','-')}/{ciudad.replace(' ','-')}?page={pg}"
            try:
                resp = client.get(url)
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select(".listingBox, .item-list, article.listing, .business-card")
                for card in cards:
                    lead = {"nicho": nicho, "ciudad": ciudad, "fuente": "Páginas Amarillas"}
                    name = card.select_one("h2, h3, .business-name, .nombre")
                    if name:
                        lead["nombre"] = name.get_text(strip=True)
                    phone = card.select_one("[class*='phone'], [class*='tel'], .telefono")
                    if phone:
                        lead["telefono"] = phone.get_text(strip=True)
                    addr = card.select_one("[class*='address'], .direccion")
                    if addr:
                        lead["direccion"] = addr.get_text(strip=True)
                    if lead.get("nombre"):
                        leads.append(lead)
                    if len(leads) >= cantidad:
                        break
            except Exception:
                pass
            if len(leads) >= cantidad:
                break

    return leads[:cantidad]


def main():
    parser = argparse.ArgumentParser(description="Scraper de leads para n8n")
    parser.add_argument("--nicho",    required=True,  help="Tipo de negocio. Ej: restaurantes")
    parser.add_argument("--ciudad",   required=True,  help="Ciudad. Ej: Bogota")
    parser.add_argument("--cantidad", type=int, default=20, help="Número de leads (default: 20)")
    parser.add_argument("--fuente",   default="google", choices=["google", "directorios"],
                        help="Fuente: google (default) o directorios")
    parser.add_argument("--muestra",  type=int, default=5,
                        help="Leads de muestra para preview en email (default: 5)")
    args = parser.parse_args()

    try:
        # Scraping
        if args.fuente == "google":
            leads = asyncio.run(scrape_google_maps_async(args.nicho, args.ciudad, args.cantidad))
        else:
            leads = scrape_directorios(args.nicho, args.ciudad, args.cantidad)

        if not leads:
            print(json.dumps({"status": "error", "mensaje": "No se encontraron leads"}))
            sys.exit(1)

        # Exportar Excel
        path = _output_path(args.nicho, args.ciudad)
        export_excel(leads, path)

        # Muestra para email (primeros N con teléfono)
        muestra = [l for l in leads if l.get("telefono")][:args.muestra]
        if not muestra:
            muestra = leads[:args.muestra]

        # Output JSON para n8n
        result = {
            "status": "ok",
            "archivo": str(path),
            "total_leads": len(leads),
            "nicho": args.nicho,
            "ciudad": args.ciudad,
            "fuente": args.fuente,
            "muestra": muestra,  # n8n usa esto para el email de venta
        }
        print(json.dumps(result, ensure_ascii=False))

    except Exception as e:
        print(json.dumps({"status": "error", "mensaje": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
