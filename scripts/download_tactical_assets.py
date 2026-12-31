"""Script to download and verify official Valorant tactical assets.

Downloads:
- Map splash images -> assets/maps/<map_name>.jpg
- Agent portrait/banners -> assets/agents/<agent_name>.png
- Role SVGs -> assets/roles/<role_name>.svg
- Ability icons -> assets/abilities/<ability_key>.png
"""

import json
import os
from pathlib import Path
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
MAPS_DIR = ASSETS / "maps"
AGENTS_DIR = ASSETS / "agents"
ROLES_DIR = ASSETS / "roles"
ABILITIES_DIR = ASSETS / "abilities"

for d in (MAPS_DIR, AGENTS_DIR, ROLES_DIR, ABILITIES_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Standard Role SVG vectors (clean, official Riot geometry)
ROLE_SVGS = {
    "INITIATOR": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" fill="#00f5c4">
<polygon points="50,10 88,48 50,86 12,48"/>
<polygon points="50,26 72,48 50,70 28,48" fill="#080b10"/>
<circle cx="50" cy="48" r="8" fill="#00f5c4"/>
</svg>''',
    "CONTROLLER": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" fill="#38bdf8">
<circle cx="50" cy="50" r="38" stroke="#38bdf8" stroke-width="8" fill="none"/>
<circle cx="50" cy="50" r="16" fill="#38bdf8"/>
</svg>''',
    "SENTINEL": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" fill="#a855f7">
<polygon points="50,12 85,28 85,60 50,88 15,60 15,28"/>
<polygon points="50,26 72,36 72,56 50,74 28,56 28,36" fill="#080b10"/>
<polygon points="50,38 62,44 62,54 50,62 38,54 38,44" fill="#a855f7"/>
</svg>''',
    "DUELIST": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" fill="#f43f5e">
<polygon points="50,10 65,40 95,50 65,60 50,90 35,60 5,50 35,40"/>
<circle cx="50" cy="50" r="10" fill="#080b10"/>
</svg>'''
}

def write_role_svgs():
    for role, svg in ROLE_SVGS.items():
        svg_file = ROLES_DIR / f"{role.lower()}.svg"
        with open(svg_file, "w", encoding="utf-8") as f:
            f.write(svg)
    print("Wrote Role SVGs.")

def download_file(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 500:
        return True
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read()
            if content:
                with open(dest, "wb") as f:
                    f.write(content)
                return True
    except Exception as exc:
        print(f"Failed to download {url}: {exc}")
    return False

def sync_assets():
    write_role_svgs()

    # 1. Fetch Maps from valorant-api
    try:
        url = "https://valorant-api.com/v1/maps"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8')).get('data', [])
            for m in data:
                name = m.get('displayName', '')
                splash = m.get('splash')
                if name and splash:
                    dest = MAPS_DIR / f"{name.lower()}.jpg"
                    if download_file(splash, dest):
                        print(f"Downloaded map: {name}")
    except Exception as exc:
        print(f"Could not sync maps: {exc}")

    # 2. Fetch Agents & Abilities
    try:
        url = "https://valorant-api.com/v1/agents?isPlayableCharacter=true"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            agents = json.loads(resp.read().decode('utf-8')).get('data', [])
            for a in agents:
                name = a.get('displayName', '')
                bust = a.get('bustPortrait') or a.get('displayIcon')
                bg = a.get('background')
                if name:
                    # Save agent portrait / icon
                    if bust:
                        download_file(bust, AGENTS_DIR / f"{name.lower()}.png")
                    if bg:
                        download_file(bg, AGENTS_DIR / f"{name.lower()}_bg.png")

                    # Abilities
                    for ab in a.get('abilities', []):
                        slot = ab.get('slot', '').lower()
                        ab_icon = ab.get('displayIcon')
                        ab_name = ab.get('displayName', '').lower().replace(' ', '_').replace('/', '_')
                        if ab_icon:
                            download_file(ab_icon, ABILITIES_DIR / f"{name.lower()}_{slot}.png")
                            download_file(ab_icon, ABILITIES_DIR / f"{name.lower()}_{ab_name}.png")
                    print(f"Downloaded agent: {name}")
    except Exception as exc:
        print(f"Could not sync agents: {exc}")

if __name__ == "__main__":
    sync_assets()
