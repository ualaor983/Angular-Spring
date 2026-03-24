#!/usr/bin/env python3
"""
Terraria Wiki Item Scraper
==========================
Extracts ALL items from the official Terraria Wiki (https://terraria.wiki.gg)
using the MediaWiki API. No HTML scraping — only API calls.

Outputs: items.json with item_id, name, internal_name, image_url,
         recipes (all), used_in (full), and obtain_sources.

Python 3.11+ required.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import html
import json
import logging
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests

# ──────────────────────────── constants ────────────────────────────

API_URL = "https://terraria.wiki.gg/api.php"
CATEGORY = "Category:Items"
USER_AGENT = "TerrariaWikiScraper/1.0 (Educational; Python/3.11; +https://github.com)"
REQUEST_DELAY = 0.6          # seconds between API calls (respect rate limits)
MAX_RETRIES = 4              # retry count on transient failures
BACKOFF_BASE = 1.5           # exponential backoff multiplier
CACHE_DIR = Path("_cache")   # disk cache directory
BATCH_SIZE = 50              # pages per batch for wikitext fetch

# ──────────────────────────── logging ──────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("scraper")


# ═══════════════════════════════════════════════════════════════════
#  WikiSession — HTTP session with rate limiting, retries & cache
# ═══════════════════════════════════════════════════════════════════

class WikiSession:
    """Thin wrapper around requests.Session with rate-limiting,
    automatic retries and an optional disk cache."""

    def __init__(self, *, delay: float = REQUEST_DELAY, use_cache: bool = True):
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": USER_AGENT})
        self._delay = delay
        self._use_cache = use_cache
        self._last_request: float = 0.0
        self._request_count: int = 0

        if self._use_cache:
            CACHE_DIR.mkdir(exist_ok=True)

    # ── public ────────────────────────────────────────────────────

    def get(self, params: dict[str, Any]) -> dict:
        """Make a GET request to the wiki API with caching + retries."""
        params.setdefault("format", "json")
        params.setdefault("utf8", "1")

        # Check cache first
        if self._use_cache:
            cached = self._read_cache(params)
            if cached is not None:
                return cached

        # Rate limiting
        self._rate_limit()

        # Retry loop
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = self._session.get(API_URL, params=params, timeout=30)

                # Handle rate limit (429)
                if resp.status_code == 429:
                    wait = BACKOFF_BASE ** attempt
                    log.warning("HTTP 429 — esperando %.1fs (intento %d/%d)",
                                wait, attempt, MAX_RETRIES)
                    time.sleep(wait)
                    continue

                resp.raise_for_status()
                data: dict = resp.json()

                if self._use_cache:
                    self._write_cache(params, data)

                self._request_count += 1
                return data

            except (requests.RequestException, ValueError) as exc:
                if attempt == MAX_RETRIES:
                    log.error("Fallo tras %d intentos: %s", MAX_RETRIES, exc)
                    raise
                wait = BACKOFF_BASE ** attempt
                log.warning("Error (%s) — reintento en %.1fs (%d/%d)",
                            exc, wait, attempt, MAX_RETRIES)
                time.sleep(wait)

        # Shouldn't reach here, but just in case
        raise RuntimeError("Agotados los reintentos")

    @property
    def request_count(self) -> int:
        return self._request_count

    # ── private ───────────────────────────────────────────────────

    def _rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self._delay:
            time.sleep(self._delay - elapsed)
        self._last_request = time.monotonic()

    def _cache_key(self, params: dict) -> str:
        raw = json.dumps(params, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()

    def _read_cache(self, params: dict) -> dict | None:
        path = CACHE_DIR / f"{self._cache_key(params)}.json"
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return None
        return None

    def _write_cache(self, params: dict, data: dict) -> None:
        path = CACHE_DIR / f"{self._cache_key(params)}.json"
        try:
            path.write_text(json.dumps(data, ensure_ascii=False),
                            encoding="utf-8")
        except OSError:
            pass  # non-critical


# ═══════════════════════════════════════════════════════════════════
#  Step 1: Fetch all page titles from Category:Items
# ═══════════════════════════════════════════════════════════════════

def _process_category_entries(
    batch: list[dict[str, Any]],
    members: list[dict[str, Any]],
    cats_to_visit: list[str],
    seen_pages: set[int],
    seen_cats: set[str],
    limit: int | None,
) -> bool:
    """Process a batch of category members. Returns True if limit reached."""
    for entry in batch:
        if limit and len(members) >= limit:
            return True

        if entry.get("type") == "subcat":
            subcat_title = entry["title"]
            if subcat_title not in seen_cats:
                seen_cats.add(subcat_title)
                cats_to_visit.append(subcat_title)
        elif entry.get("ns", 0) == 0:
            pid = entry["pageid"]
            if pid not in seen_pages:
                seen_pages.add(pid)
                members.append({"pageid": pid, "title": entry["title"]})
    return False


def _fetch_category_pages(
    session: WikiSession,
    cat_title: str,
    members: list[dict[str, Any]],
    cats_to_visit: list[str],
    seen_pages: set[int],
    seen_cats: set[str],
    limit: int | None,
) -> None:
    """Fetch all pages from a single category. Appends subcats to visit queue."""
    params: dict[str, Any] = {
        "action": "query",
        "list": "categorymembers",
        "cmtitle": cat_title,
        "cmlimit": "500",
        "cmprop": "ids|title|type",
        "cmtype": "page|subcat",
    }
    while True:
        if limit and len(members) >= limit:
            break

        data = session.get(params)
        batch = data.get("query", {}).get("categorymembers", [])

        if _process_category_entries(batch, members, cats_to_visit, seen_pages, seen_cats, limit):
            break

        log.info("Categoría '%s': %d páginas totales hasta ahora…",
                 cat_title.replace("Category:", ""), len(members))

        cont = data.get("continue")
        if not cont:
            break
        params.update(cont)


def get_all_category_members(
    session: WikiSession,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Return list of {pageid, title} for every page in Category:Items,
    traversing all subcategories iteratively."""
    seen_pages: set[int] = set()
    seen_cats: set[str] = {CATEGORY}
    members: list[dict[str, Any]] = []
    cats_to_visit: list[str] = [CATEGORY]

    while cats_to_visit:
        if limit and len(members) >= limit:
            break
        
        cat_title = cats_to_visit.pop(0)
        _fetch_category_pages(
            session, cat_title, members, cats_to_visit, seen_pages, seen_cats, limit
        )

    if limit and len(members) > limit:
        members = members[:limit]

    log.info("Total de páginas en Category:Items (recursivo): %d", len(members))
    return members


# ═══════════════════════════════════════════════════════════════════
#  Step 2: Fetch wikitext in batches
# ═══════════════════════════════════════════════════════════════════

def get_pages_wikitext(
    session: WikiSession,
    titles: list[str],
) -> dict[str, dict]:
    """Fetch wikitext for a list of page titles (batched by BATCH_SIZE).
    Returns {title: {pageid, wikitext}}."""
    result: dict[str, dict] = {}

    for i in range(0, len(titles), BATCH_SIZE):
        batch = titles[i:i + BATCH_SIZE]
        params = {
            "action": "query",
            "titles": "|".join(batch),
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
        }
        data = session.get(params)
        pages = data.get("query", {}).get("pages", {})

        for _pid, page_data in pages.items():
            title = page_data.get("title", "")
            pageid = page_data.get("pageid", 0)
            revisions = page_data.get("revisions", [])
            wikitext = ""
            if revisions:
                slots = revisions[0].get("slots", {})
                main_slot = slots.get("main", {})
                wikitext = main_slot.get("*", "")
            result[title] = {"pageid": pageid, "wikitext": wikitext}

        log.info("Wikitext obtenido: %d/%d páginas", len(result), len(titles))

    return result


# ═══════════════════════════════════════════════════════════════════
#  Step 3: Parse {{item infobox}} from raw wikitext
# ═══════════════════════════════════════════════════════════════════

def _find_template(wikitext: str, template_name: str) -> str | None:
    """Find the outermost occurrence of {{template_name ...}} handling
    nested braces correctly. Returns the full template string or None."""
    pattern = re.compile(
        r"\{\{\s*" + re.escape(template_name),
        re.IGNORECASE,
    )
    match = pattern.search(wikitext)
    if not match:
        return None

    start = match.start()
    depth = 0
    i = start
    while i < len(wikitext) - 1:
        if wikitext[i:i + 2] == "{{":
            depth += 1
            i += 2
        elif wikitext[i:i + 2] == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                return wikitext[start:i]
        else:
            i += 1
    return None


def _extract_template_params(template_text: str) -> dict[str, str]:
    """Extract named parameters from a template string.
    E.g. '{{item infobox | auto = 3507 | listcat = shortswords}}'
    → {'auto': '3507', 'listcat': 'shortswords'}
    """
    # Remove outer {{ and }}
    inner = template_text[2:-2]
    # Remove template name (everything before the first |)
    parts = inner.split("|", 1)
    if len(parts) < 2:
        return {}
    param_str = parts[1]

    params: dict[str, str] = {}
    # Split on | that is NOT inside nested {{ }}
    depth = 0
    current = ""
    for char in param_str:
        if char == "{":
            depth += 1
            current += char
        elif char == "}":
            depth -= 1
            current += char
        elif char == "|" and depth == 0:
            _parse_kv(current, params)
            current = ""
        else:
            current += char
    if current.strip():
        _parse_kv(current, params)

    return params


def _parse_kv(text: str, dest: dict[str, str]) -> None:
    """Parse a 'key = value' pair and add to dest."""
    if "=" in text:
        key, _, value = text.partition("=")
        dest[key.strip().lower()] = value.strip()


def parse_item_infobox(wikitext: str) -> dict[str, Any] | None:
    """Parse {{item infobox}} and return extracted fields,
    or None if the template is not found."""
    tpl = _find_template(wikitext, "item infobox")
    if tpl is None:
        return None

    params = _extract_template_params(tpl)

    # item_id: from 'auto' param (primary) or 'itemid'
    item_id_raw = params.get("auto", "") or params.get("itemid", "")
    try:
        item_id = int(item_id_raw)
    except (ValueError, TypeError):
        item_id = 0

    return {
        "item_id": item_id,
    }


# ═══════════════════════════════════════════════════════════════════
#  Step 4: Helper utilities
# ═══════════════════════════════════════════════════════════════════

def _clean_html_text(text: str) -> str:
    """Decode HTML entities and strip tags."""
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", "", text)
    return text.strip()


# ═══════════════════════════════════════════════════════════════════
#  Step 5: Fetch ALL recipes from Cargo (bulk — no per-item calls)
# ═══════════════════════════════════════════════════════════════════

def _parse_cargo_ings(ings_str: str) -> list[dict[str, Any]]:
    """Parse the Cargo 'ings' field format: '¦Name¦Qty^¦Name¦Qty^...'
    Returns [{name: str, quantity: int}, ...]."""
    ingredients: list[dict[str, Any]] = []
    if not ings_str:
        return ingredients
    for part in ings_str.split("^"):
        part = part.strip()
        if not part:
            continue
        # Format: ¦ItemName¦Quantity
        segments = part.split("¦")
        # Filter out empty segments
        segments = [s for s in segments if s.strip()]
        if len(segments) >= 2:
            name = segments[0].strip()
            try:
                qty = int(segments[1].strip())
            except (ValueError, IndexError):
                qty = 1
            ingredients.append({"name": name, "quantity": qty})
        elif len(segments) == 1:
            ingredients.append({"name": segments[0].strip(), "quantity": 1})
    return ingredients


def _process_recipe_row(
    row: dict[str, Any],
    result_index: dict[str, list[dict[str, Any]]],
    ingredient_index: dict[str, list[dict[str, Any]]]
) -> int:
    """Process a single recipe row, populating the indexes. Returns 1 if processed, 0 if skipped."""
    fields = row.get("title", {})
    result_name = fields.get("result", "").strip()
    if not result_name:
        return 0

    ingredients = _parse_cargo_ings(fields.get("ings", ""))
    if not ingredients:
        return 0

    try:
        amount = int(fields.get("amount", "1") or "1")
    except ValueError:
        amount = 1

    recipe: dict[str, Any] = {
        "result_quantity": amount,
        "ingredients": ingredients,
        "station": fields.get("station", ""),
    }

    if result_name not in result_index:
        result_index[result_name] = []
    result_index[result_name].append(recipe)

    for ing in ingredients:
        ing_name = ing["name"]
        if ing_name not in ingredient_index:
            ingredient_index[ing_name] = []
        full_recipe = {
            "result": result_name,
            "result_quantity": amount,
            "ingredients": ingredients,
            "station": fields.get("station", ""),
        }
        ingredient_index[ing_name].append(full_recipe)

    return 1


def fetch_all_recipes(
    session: WikiSession,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    """Fetch ALL recipes from the Cargo Recipes table in bulk.
    Returns (result_index, ingredient_index):
      - result_index: {item_name: [recipe, ...]} — how to craft item_name
      - ingredient_index: {item_name: [recipe, ...]} — recipes that USE item_name
    """
    result_index: dict[str, list[dict[str, Any]]] = {}
    ingredient_index: dict[str, list[dict[str, Any]]] = {}
    cargo_limit = 500
    offset = 0
    total_recipes = 0

    while True:
        params: dict[str, Any] = {
            "action": "cargoquery",
            "tables": "Recipes",
            "fields": "Recipes.result=result,"
                       "Recipes.amount=amount,"
                       "Recipes.station=station,"
                       "Recipes.ings=ings",
            "where": "Recipes.legacy != '1'",
            "limit": str(cargo_limit),
            "offset": str(offset),
        }

        data = session.get(params)
        rows = data.get("cargoquery", [])

        if not rows:
            break

        for row in rows:
            total_recipes += _process_recipe_row(row, result_index, ingredient_index)

        log.info("Recetas Cargo: %d recetas descargadas…", total_recipes)

        if len(rows) < cargo_limit:
            break
        offset += cargo_limit

    log.info("Total recetas: %d (result keys: %d, ingredient keys: %d)",
             total_recipes, len(result_index), len(ingredient_index))
    return result_index, ingredient_index


# ═══════════════════════════════════════════════════════════════════
#  Step 6b: Fetch item image URLs in batch
# ═══════════════════════════════════════════════════════════════════

def fetch_image_urls(
    session: WikiSession,
    item_names: list[str],
) -> dict[str, str | None]:
    """Fetch image URLs for a list of items in batches.
    Uses the convention File:{Item Name}.png → wiki image URL.
    Returns {item_name: url_or_None}."""
    result: dict[str, str | None] = {}

    for i in range(0, len(item_names), BATCH_SIZE):
        batch = item_names[i:i + BATCH_SIZE]
        file_titles = [f"File:{name}.png" for name in batch]
        params = {
            "action": "query",
            "titles": "|".join(file_titles),
            "prop": "imageinfo",
            "iiprop": "url",
        }
        data = session.get(params)
        pages = data.get("query", {}).get("pages", {})

        # Build a map from normalized title → URL
        title_to_url: dict[str, str] = {}
        for _pid, page_data in pages.items():
            title = page_data.get("title", "")
            imageinfo = page_data.get("imageinfo", [])
            if imageinfo:
                # Remove cache-buster query param for cleaner URLs
                url = imageinfo[0].get("url", "")
                if url:
                    title_to_url[title] = url.split("?")[0]

        # Map back to item names
        for name in batch:
            file_title = f"File:{name}.png"
            result[name] = title_to_url.get(file_title)

        log.info("Imágenes obtenidas: %d/%d items", len(result), len(item_names))

    return result


# ═══════════════════════════════════════════════════════════════════
#  Step 6c: Fetch obtain sources from Cargo Drops table
# ═══════════════════════════════════════════════════════════════════

def _clean_rate_html(rate_html: str) -> str:
    """Extract the normal-mode drop rate from HTML markup.
    E.g. '<span class="m-normal">1%</span>...' → '1%'
    Or '<span class="chance" data-sort-value="10">1/10 (10%)</span>' → '1/10 (10%)'
    """
    # Try normal mode rate first
    m = re.search(r'class="m-normal">(.*?)</span>', rate_html)
    if m:
        return _clean_html_text(m.group(1))
    # Try generic chance span
    m = re.search(r'class="chance"[^>]*>(.*?)</span>', rate_html)
    if m:
        return _clean_html_text(m.group(1))
    # Fallback: strip all tags
    return _clean_html_text(rate_html)


def _clean_quantity_html(qty_html: str) -> str:
    """Extract clean quantity text from HTML."""
    return _clean_html_text(qty_html) or "1"


def _extract_condition(custom_html: str) -> str:
    """Extract condition text from the 'custom' HTML field.
    E.g. '<span class="note">(on Windy Days)</span>' → 'on Windy Days'
    Or '<span class="note2">(if 100% of damage...)</span>' → 'if 100% of damage...'
    """
    if not custom_html:
        return ""
    # Match note/note2 spans with parenthesized conditions
    m = re.search(r'class="note2?"[^>]*>\(?([^<]+?)\)?</span>', custom_html)
    if m:
        return m.group(1).strip().strip("()")
    return ""


def _classify_source(source_name: str, town_npcs: set[str]) -> str:
    """Classify a drop source as 'npc' (friendly), 'enemy', or 'chest'."""
    lower = source_name.lower()
    # Chests and crates
    if any(kw in lower for kw in ("chest", "crate", "grab bag", "present",
                                   "goodie bag", "treasure bag")):
        return "chest"
    # Town/friendly NPCs
    if source_name in town_npcs:
        return "npc"
    # Default: enemy/boss
    return "enemy"


def fetch_town_npcs(session: WikiSession) -> set[str]:
    """Fetch all friendly/town NPC names from Cargo NPCs table.
    These have type='nPC' in the wiki's Cargo database."""
    town_npcs: set[str] = set()
    params: dict[str, Any] = {
        "action": "cargoquery",
        "tables": "NPCs",
        "fields": "NPCs.nameraw=name",
        "where": "NPCs.type='nPC'",
        "limit": "500",
    }
    try:
        data = session.get(params)
        for row in data.get("cargoquery", []):
            name = row.get("title", {}).get("name", "")
            if name:
                town_npcs.add(name)
        log.info("NPCs amigables encontrados: %d", len(town_npcs))
    except Exception as exc:
        log.warning("Error al obtener lista de NPCs amigables: %s", exc)
    return town_npcs


def _process_obtain_source_row(
    row: dict[str, Any],
    result: dict[str, list[dict[str, Any]]],
    town_npcs: set[str]
) -> None:
    """Process a single row from the Cargo Drops table and append to result."""
    fields = row.get("title", {})
    item_name = fields.get("item", "")
    if not item_name:
        return

    source_name = fields.get("source", "")
    modes: list[str] = []
    if fields.get("normal") == "1":
        modes.append("normal")
    if fields.get("expert") == "1":
        modes.append("expert")
    if fields.get("master") == "1":
        modes.append("master")

    source_entry: dict[str, Any] = {
        "source": source_name,
        "source_type": _classify_source(source_name, town_npcs),
        "rate": _clean_rate_html(fields.get("rate", "")),
        "quantity": _clean_quantity_html(fields.get("quantity", "")),
    }

    condition = _extract_condition(fields.get("custom", ""))
    if condition:
        source_entry["condition"] = condition

    if len(modes) < 3:
        source_entry["modes"] = modes

    if item_name not in result:
        result[item_name] = []
    result[item_name].append(source_entry)


def fetch_obtain_sources(
    session: WikiSession,
    item_names: list[str],
    town_npcs: set[str],
) -> dict[str, list[dict[str, Any]]]:
    """Query the Cargo Drops table for all item names.
    Returns {item_name: [{source, source_type, rate, quantity,
                          condition, modes}, ...]}."""
    result: dict[str, list[dict[str, Any]]] = {}
    cargo_limit = 500  # Cargo API max per request

    for i in range(0, len(item_names), BATCH_SIZE):
        batch = item_names[i:i + BATCH_SIZE]
        # Build WHERE clause: item IN ('Name1', 'Name2', ...)
        escaped = [name.replace("'", "''") for name in batch]
        where_clause = "Drops.item IN ('" + "','".join(escaped) + "')"

        params: dict[str, Any] = {
            "action": "cargoquery",
            "tables": "Drops",
            "fields": "Drops._pageName=source,Drops.item=item,"
                       "Drops.rate=rate,Drops.quantity=quantity,"
                       "Drops.custom=custom,"
                       "Drops.normal=normal,Drops.expert=expert,"
                       "Drops.master=master",
            "where": where_clause,
            "limit": str(cargo_limit),
        }

        try:
            data = session.get(params)
            rows = data.get("cargoquery", [])
            for row in rows:
                _process_obtain_source_row(row, result, town_npcs)
        except Exception as exc:
            log.warning("Error al consultar Cargo Drops (batch %d): %s",
                        i // BATCH_SIZE + 1, exc)

        log.info("Fuentes de obtención: %d/%d items consultados",
                 min(i + BATCH_SIZE, len(item_names)), len(item_names))

    return result


# ═══════════════════════════════════════════════════════════════════
#  Step 7: Main processing pipeline
# ═══════════════════════════════════════════════════════════════════

def process_items(
    members: list[dict[str, Any]],
    pages_data: dict[str, dict],
    image_urls: dict[str, str | None],
    obtain_sources: dict[str, list[dict[str, Any]]],
    recipe_index: dict[str, list[dict[str, Any]]],
    used_in_index: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Process all items: parse infoboxes and assign recipes from indexes."""
    items: list[dict[str, Any]] = []
    skipped = 0

    for idx, member in enumerate(members):
        title = member["title"]

        page = pages_data.get(title)
        if not page or not page.get("wikitext"):
            skipped += 1
            continue

        wikitext = page["wikitext"]

        # Parse infobox
        infobox = parse_item_infobox(wikitext)
        if infobox is None:
            skipped += 1
            log.debug("Sin infobox, omitiendo: %s", title)
            continue

        item_id = infobox.get("item_id", 0)
        has_data = (
            recipe_index.get(title)
            or used_in_index.get(title)
            or obtain_sources.get(title)
        )
        if item_id == 0 and not has_data:
            skipped += 1
            log.debug("Sin item_id ni datos útiles, omitiendo: %s", title)
            continue

        item: dict[str, Any] = {
            "item_id": infobox.get("item_id", 0),
            "name": title,
            "image_url": image_urls.get(title),
            "recipes": recipe_index.get(title, []),
            "used_in": used_in_index.get(title, []),
            "obtain_sources": obtain_sources.get(title, []),
        }

        items.append(item)

        if (idx + 1) % 50 == 0:
            log.info("Progreso: %d/%d items procesados (%d omitidos)",
                     idx + 1, len(members), skipped)

    log.info("Procesamiento completo: %d items, %d omitidos", len(items), skipped)
    return items


def save_output(items: list[dict[str, Any]], output_path: str) -> None:
    """Write the final JSON output wrapped in metadata, sorted by item_id."""
    # Sort by item_id (items with id=0 go to the end)
    items.sort(key=lambda x: (x.get("item_id", 0) == 0, x.get("item_id", 0)))

    output = {
        "metadata": {
            "total_items": len(items),
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "source": "https://terraria.wiki.gg",
        },
        "items": items,
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    size_mb = os.path.getsize(output_path) / (1024 * 1024)
    log.info("Guardado: %s (%.2f MB, %d items)", output_path, size_mb, len(items))


# ═══════════════════════════════════════════════════════════════════
#  CLI & Main
# ═══════════════════════════════════════════════════════════════════

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Terraria Wiki Item Scraper — extrae todos los items "
                    "de la wiki oficial usando la API de MediaWiki.",
    )
    parser.add_argument(
        "-o", "--output",
        default="items.json",
        help="Ruta del archivo JSON de salida (default: items.json)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limitar a N items (para pruebas)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=REQUEST_DELAY,
        help=f"Segundos entre requests (default: {REQUEST_DELAY})",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Desactivar caché en disco",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Activar logging DEBUG",
    )
    return parser.parse_args()


def main() -> None:
    """Entry point: orchestrates the full scraping pipeline."""
    args = parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    log.info("=" * 60)
    log.info("  Terraria Wiki Item Scraper")
    log.info("=" * 60)
    log.info("API: %s", API_URL)
    log.info("Delay: %.1fs | Caché: %s",
             args.delay,
             "OFF" if args.no_cache else "ON")
    if args.limit:
        log.info("Límite: %d items", args.limit)

    session = WikiSession(delay=args.delay, use_cache=not args.no_cache)
    start_time = time.time()

    # ── Step 1: Get all category members ──────────────────────────
    log.info("─" * 40)
    log.info("Paso 1: Obteniendo miembros de %s…", CATEGORY)
    members = get_all_category_members(session, limit=args.limit)

    if not members:
        log.error("No se encontraron items. Abortando.")
        sys.exit(1)

    # ── Step 2: Fetch wikitext in batches ─────────────────────────
    log.info("─" * 40)
    log.info("Paso 2: Descargando wikitext de %d páginas…", len(members))
    titles = [m["title"] for m in members]
    pages_data = get_pages_wikitext(session, titles)

    # ── Step 3: Fetch image URLs ──────────────────────────────────
    log.info("─" * 40)
    log.info("Paso 3: Obteniendo URLs de imágenes…")
    image_urls = fetch_image_urls(session, titles)

    # ── Step 4: Fetch town NPC list + obtain sources from Cargo ───
    log.info("─" * 40)
    log.info("Paso 4a: Obteniendo lista de NPCs amigables…")
    town_npcs = fetch_town_npcs(session)

    log.info("Paso 4b: Obteniendo fuentes de obtención (Cargo Drops)…")
    obtain_sources = fetch_obtain_sources(session, titles, town_npcs)

    # ── Step 5: Fetch ALL recipes from Cargo (bulk) ──────────────
    log.info("─" * 40)
    log.info("Paso 5: Descargando TODAS las recetas (Cargo Recipes)…")
    recipe_index, used_in_index = fetch_all_recipes(session)

    # ── Step 6: Parse infoboxes and assemble items ───────────────
    log.info("─" * 40)
    log.info("Paso 6: Parseando infoboxes y ensamblando items…")
    items = process_items(
        members,
        pages_data,
        image_urls,
        obtain_sources,
        recipe_index,
        used_in_index,
    )

    # ── Step 7: Save output ───────────────────────────────────────
    log.info("─" * 40)
    log.info("Paso 7: Guardando resultado…")
    save_output(items, args.output)

    elapsed = time.time() - start_time
    log.info("─" * 40)
    log.info("✅ Completado en %.1f segundos (%d requests API)",
             elapsed, session.request_count)
    log.info("   Items extraídos: %d", len(items))
    log.info("   Archivo: %s", args.output)


if __name__ == "__main__":
    main()
