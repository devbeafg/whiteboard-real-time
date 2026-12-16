import math
import os
import random
import xml.etree.ElementTree as ET
from pathlib import Path
import httpx

PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "")
LOCAL_ASSETS_DIR = Path("assets/template")

OPENMOJI_CODES = [
    "1F339",  # Rosa
    "1F431",  # Gato
    "1F3E0",  # Casa
    "1F680",  # Foguete
    "1F98B",  # Borboleta
    "1F335",  # Cacto
    "1F422",  # Tartaruga
    "1F382",  # Bolo
    "1F6B2",  # Bicicleta
    "26F5",   # Barco a vela
]

SEARCH_THEMES = [
    "flower", "cat", "house", "tree", "bird", "fish", "bicycle", "castle", "boat", "dragon"
]

DRAWABLE_TAGS = {"path", "circle", "ellipse", "rect", "polygon", "polyline", "line"}


class TemplateService:
    def __init__(self):
        self.headers = {"User-Agent": "CollabWhiteboardPortfolio/1.0"}

    async def generate_round_template(self, user_ids: list[str]) -> dict:
        sources = ["local", "openmoji", "iconify", "wikimedia"]
        if PIXABAY_API_KEY:
            sources.append("pixabay")

        random.shuffle(sources)

        raw_asset = None
        used_source = "builtin"

        for source in sources:
            try:
                if source == "local":
                    raw_asset = self._fetch_local()
                elif source == "openmoji":
                    raw_asset = await self._fetch_openmoji()
                elif source == "iconify":
                    raw_asset = await self._fetch_iconify()
                elif source == "wikimedia":
                    raw_asset = await self._fetch_wikimedia()
                elif source == "pixabay":
                    raw_asset = await self._fetch_pixabay()

                if raw_asset:
                    used_source = source
                    break
            except Exception:
                continue

        if not raw_asset:
            raw_asset = {"format": "svg", "content": self._builtin_fallback_svg()}

        if raw_asset["format"] == "svg":
            clean_svg, total_parts = self._normalize_and_index_svg(raw_asset["content"])
            assignment = self._assign_parts(user_ids, total_parts)
            return {
                "source": used_source,
                "format": "svg",
                "svg_content": clean_svg,
                "image_url": None,
                "assignment": assignment,
            }
        else:
            assignment = self._assign_organic_polygons(user_ids)
            return {
                "source": used_source,
                "format": "image",
                "svg_content": None,
                "image_url": raw_asset["url"],
                "assignment": assignment,
            }

    # --- PROVEDORES DE IMAGEM ---

    def _fetch_local(self) -> dict | None:
        if not LOCAL_ASSETS_DIR.exists():
            return None
        files = list(LOCAL_ASSETS_DIR.glob("*.svg"))
        if not files:
            return None
        chosen = random.choice(files)
        return {"format": "svg", "content": chosen.read_text(encoding="utf-8")}

    async def _fetch_openmoji(self) -> dict | None:
        code = random.choice(OPENMOJI_CODES)
        url = f"https://jsdelivr.net{code}.svg"
        async with httpx.AsyncClient(timeout=6.0) as client:
            res = await client.get(url, headers=self.headers)
            if res.status_code == 200 and "<svg" in res.text:
                return {"format": "svg", "content": res.text}
        return None

    async def _fetch_iconify(self) -> dict | None:
        theme = random.choice(SEARCH_THEMES)
        prefixes = "streamline-freehand,icon-park-outline,game-icons,lucide"
        search_url = f"https://iconify.design{theme}&prefixes={prefixes}&limit=15"

        async with httpx.AsyncClient(timeout=6.0) as client:
            res = await client.get(search_url, headers=self.headers)
            if res.status_code != 200:
                return None
            icons = res.json().get("icons", [])
            if not icons:
                return None

            chosen = random.choice(icons)
            prefix, name = chosen.split(":")
            svg_url = f"https://iconify.design{prefix}/{name}.svg"
            svg_res = await client.get(svg_url, headers=self.headers)
            if svg_res.status_code == 200 and "<svg" in svg_res.text:
                return {"format": "svg", "content": svg_res.text}
        return None

    async def _fetch_wikimedia(self) -> dict | None:
        theme = random.choice(SEARCH_THEMES)
        url = (
            "https://wikimedia.org"
            f"?action=query&generator=search&gsrsearch=filetype:svg+{theme}+outline"
            "&gsrnamespace=6&gsrlimit=10&prop=imageinfo&iiprop=url&format=json"
        )
        async with httpx.AsyncClient(timeout=6.0) as client:
            res = await client.get(url, headers=self.headers)
            if res.status_code != 200:
                return None
            pages = res.json().get("query", {}).get("pages", {})
            urls = [
                p["imageinfo"][0]["url"]
                for p in pages.values()
                if "imageinfo" in p and p["imageinfo"][0]["url"].endswith(".svg")
            ]
            if not urls:
                return None

            svg_res = await client.get(random.choice(urls), headers=self.headers)
            if svg_res.status_code == 200 and "<svg" in svg_res.text:
                return {"format": "svg", "content": svg_res.text}
        return None

    async def _fetch_pixabay(self) -> dict | None:
        theme = random.choice(SEARCH_THEMES)
        url = (
            f"https://pixabay.com{PIXABAY_API_KEY}"
            f"&q={theme}+line+art&image_type=vector&colors=grayscale&per_page=15"
        )
        async with httpx.AsyncClient(timeout=6.0) as client:
            res = await client.get(url, headers=self.headers)
            if res.status_code != 200:
                return None
            hits = res.json().get("hits", [])
            if not hits:
                return None
            chosen = random.choice(hits)
            return {"format": "image", "url": chosen["largeImageURL"]}

    # --- NORMALIZAÇÃO E DIVISÃO ---

    def _normalize_and_index_svg(self, svg_text: str) -> tuple[str, int]:
        ET.register_namespace("", "http://w3.org")
        root = ET.fromstring(svg_text)

        # Garante viewBox se o SVG só tiver width/height
        if "viewBox" not in root.attrib:
            w = root.attrib.get("width", "200").replace("px", "")
            h = root.attrib.get("height", "200").replace("px", "")
            root.set("viewBox", f"0 0 {w} {h}")

        part_idx = 0
        for elem in root.iter():
            tag_name = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
            if tag_name in DRAWABLE_TAGS:
                elem.set("fill", "none")
                elem.set("stroke", "#94a3b8")
                elem.set("stroke-width", "2")
                elem.set("stroke-linecap", "round")
                elem.set("stroke-linejoin", "round")
                elem.set("data-part-idx", str(part_idx))
                if "style" in elem.attrib:
                    del elem.attrib["style"]
                part_idx += 1

        return ET.tostring(root, encoding="unicode"), part_idx

    def _assign_parts(self, user_ids: list[str], total_parts: int) -> dict:
        num_users = len(user_ids)

        if num_users == 1:
            return {
                user_ids[0]: {
                    "mode": "full",
                    "part_indices": list(range(total_parts)),
                    "polygon": None,
                }
            }

        if total_parts >= num_users:
            assignment = {}
            chunk_size = math.ceil(total_parts / num_users)
            for i, uid in enumerate(user_ids):
                start = i * chunk_size
                end = min(start + chunk_size, total_parts)
                assignment[uid] = {
                    "mode": "svg_parts",
                    "part_indices": list(range(start, end)),
                    "polygon": None,
                }
            return assignment

        return self._assign_organic_polygons(user_ids)

    def _assign_organic_polygons(self, user_ids: list[str]) -> dict:
        num_users = len(user_ids)
        if num_users == 1:
            return {user_ids[0]: {"mode": "full", "part_indices": None, "polygon": None}}

        cx = round(random.uniform(0.38, 0.62), 2)
        cy = round(random.uniform(0.38, 0.62), 2)

        weights = [random.uniform(0.7, 1.4) for _ in range(num_users)]
        total_w = sum(weights)
        angles = [0.0]
        acc = 0.0
        for w in weights:
            acc += (w / total_w) * 2 * math.pi
            angles.append(acc)

        assignment = {}
        for i, uid in enumerate(user_ids):
            a1, a2 = angles[i], angles[i + 1]
            mid = (a1 + a2) / 2
            p1 = [round(cx + 1.5 * math.cos(a1), 3), round(cy + 1.5 * math.sin(a1), 3)]
            p_mid = [round(cx + 1.5 * math.cos(mid), 3), round(cy + 1.5 * math.sin(mid), 3)]
            p2 = [round(cx + 1.5 * math.cos(a2), 3), round(cy + 1.5 * math.sin(a2), 3)]

            assignment[uid] = {
                "mode": "polygon_clip",
                "part_indices": None,
                "polygon": [[cx, cy], p1, p_mid, p2],
            }
        return assignment

    def _builtin_fallback_svg(self) -> str:
        return (
            '<svg xmlns="http://w3.org" viewBox="0 0 200 200">'
            '<path d="M100 180 L100 90" />'
            '<path d="M100 140 Q70 120 65 145 Q85 155 100 140" />'
            '<path d="M100 125 Q130 105 135 130 Q115 140 100 125" />'
            '<circle cx="100" cy="65" r="28" />'
            '<circle cx="100" cy="65" r="14" />'
            "</svg>"
        )


template_service = TemplateService()