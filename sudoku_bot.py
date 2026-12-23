#!/usr/bin/env python3
"""
🧩 Auto-Sudoku Bot (Async Ultra-Fast & Robust)
Résout automatiquement les Sudoku sur sudoku.com avec une vitesse maximale.
Correction: Parsing robuste des missions API (flat strings).
"""

import asyncio
import json
import time
import sys
import random
from playwright.async_api import async_playwright

# ── Config ───────────────────────────────────────────────────────────────────

LEVELS = {
    "1": {"name": "Facile",    "url": "https://sudoku.com/fr/easy/"},
    "2": {"name": "Moyen",     "url": "https://sudoku.com/fr/medium/"},
    "3": {"name": "Difficile", "url": "https://sudoku.com/fr/hard/"},
    "4": {"name": "Expert",    "url": "https://sudoku.com/fr/expert/"},
    "5": {"name": "Maître",    "url": "https://sudoku.com/fr/master/"},
    "6": {"name": "Extrême",   "url": "https://sudoku.com/fr/extreme/"},
}

BLOCKED_DOMAINS = [
    "googlesyndication.com", "google-analytics.com", "doubleclick.net",
    "criteo.com", "pubmatic.com", "rubiconproject.com", "amazon-adsystem.com",
    "adnxs.com", "moatads.com", "ads-twitter.com", "facebook.com", "bing.com",
    "taboola.com", "outbrain.com", "scorecardresearch.com", "quantserve.com",
    "onetrust.com", "optimizely.com", "hotjar.com", "adservice.google.com",
    "securepubads.g.doubleclick.net", "pagead2.googlesyndication.com",
    "cdn.pokerquest.net", "ad.turn.com", "mathtag.com", "rlcdn.com"
]

# ── Logic Solver (Backtracking) ──────────────────────────────────────────────

def solve(board):
    empty = find_empty(board)
    if not empty:
        return True
    row, col = empty
    for i in range(1, 10):
        if is_valid(board, i, (row, col)):
            board[row][col] = i
            if solve(board):
                return True
            board[row][col] = 0
    return False

def find_empty(board):
    for i in range(len(board)):
        for j in range(len(board[0])):
            if board[i][j] == 0:
                return (i, j)
    return None

def is_valid(board, num, pos):
    # Ligne
    for j in range(len(board[0])):
        if board[pos[0]][j] == num and pos[1] != j:
            return False
    # Colonne
    for i in range(len(board)):
        if board[i][pos[1]] == num and pos[0] != i:
            return False
    # Carré 3x3
    box_x = pos[1] // 3
    box_y = pos[0] // 3
    for i in range(box_y * 3, box_y * 3 + 3):
        for j in range(box_x * 3, box_x * 3 + 3):
            if board[i][j] == num and (i, j) != pos:
                return False
    return True

def mission_to_board(mission):
    """
    Convertit la string mission (81 chars) en matrice 9x9.
    Gère les formats avec ou sans espaces/sauts de ligne.
    """
    # Nettoyage radical
    m = mission.replace(" ", "").replace("\n", "").replace("\t", "")
    
    # Securité
    if len(m) != 81:
        # On tente de prendre les 81 premiers si trop long, ou padder si trop court (cas rare)
        if len(m) > 81: 
            m = m[:81]
        else:
            m = m.ljust(81, '0')

    board = []
    for i in range(9):
        # Prend des tranches de 9 caractères
        row_str = m[i*9 : (i+1)*9]
        row = []
        for c in row_str:
            if c in '123456789':
                row.append(int(c))
            else:
                row.append(0)
        board.append(row)
    return board

# ── Canvas Info ──────────────────────────────────────────────────────────────

async def get_canvas_info(page):
    return await page.evaluate("""
        () => {
            const canvas = document.querySelector('#game canvas');
            if (!canvas) return null;
            const rect = canvas.getBoundingClientRect();
            return {
                x: rect.x,
                y: rect.y,
                width: rect.width,
                height: rect.height
            };
        }
    """)

# ── Asynchronous Filling ─────────────────────────────────────────────────────

async def fill_grid_cdp_async(cdp, empty_cells, solved_board, canvas_info):
    """
    Remplissage CDP optimisé en async batches.
    """
    cell_w = canvas_info["width"] / 9
    cell_h = canvas_info["height"] / 9
    n = len(empty_cells)

    start_time = time.time()
    tasks = []
    
    for i, (r, c) in enumerate(empty_cells):
        num = solved_board[r][c]
        cx = int(canvas_info["x"] + (c + 0.5) * cell_w)
        cy = int(canvas_info["y"] + (r + 0.5) * cell_h)
        
        # Click MouseDown
        tasks.append(cdp.send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": cx, "y": cy, "button": "left", "clickCount": 1
        }))
        # Click MouseUp
        tasks.append(cdp.send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": cx, "y": cy, "button": "left", "clickCount": 1
        }))

        # KeyDown
        key_code = 48 + num
        tasks.append(cdp.send("Input.dispatchKeyEvent", {
            "type": "keyDown", "key": str(num), "code": f"Digit{num}",
            "windowsVirtualKeyCode": key_code, "nativeVirtualKeyCode": key_code
        }))
        # KeyUp
        tasks.append(cdp.send("Input.dispatchKeyEvent", {
            "type": "keyUp", "key": str(num), "code": f"Digit{num}",
            "windowsVirtualKeyCode": key_code, "nativeVirtualKeyCode": key_code
        }))

    # Exécution par paquets pour fluidité et éviter saturation
    chunk_size = 40 # Plus gros chunks car CDP tient le choc
    for i in range(0, len(tasks), chunk_size):
        await asyncio.gather(*tasks[i:i + chunk_size])

    elapsed = time.time() - start_time
    print(f"🚀 CDP Async ({n} cells) : {elapsed:.2f}s")
    return elapsed

async def fill_grid_playwright_async(page, empty_cells, solved_board, canvas_info):
    """Fallback Playwright Async"""
    cell_w = canvas_info["width"] / 9
    cell_h = canvas_info["height"] / 9
    n = len(empty_cells)
    
    start_time = time.time()
    for i, (r, c) in enumerate(empty_cells):
        num = solved_board[r][c]
        cx = canvas_info["x"] + (c + 0.5) * cell_w
        cy = canvas_info["y"] + (r + 0.5) * cell_h
        await page.mouse.click(cx, cy)
        await page.keyboard.press(str(num))

    elapsed = time.time() - start_time
    print(f"🐢 Playwright : {n} cases remplies en {elapsed:.1f}s")
    return elapsed

# ── Main Bot Async ───────────────────────────────────────────────────────────

async def run_bot_async(level_key, num_grids):
    level = LEVELS[level_key]
    print(f"\n🎯 Niveau : {level['name']} | Grilles : {num_grids}")
    print(f"{'═' * 50}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            locale="fr-FR",
        )

        # Bloqueur de pubs
        blocked_count = [0]
        async def block_route(route):
            blocked_count[0] += 1
            try: await route.abort()
            except: pass

        page = await context.new_page()
        # Route optimisée
        for domain in BLOCKED_DOMAINS:
            await page.route(f"**/*{domain}*", block_route)

        # CDP Setup
        cdp = None
        try:
            cdp = await context.new_cdp_session(page)
            print("⚡ Mode CDP Async activé")
        except Exception:
            print("⚠️ Mode Playwright fallback")

        # Capture Mission
        mission_data = {"mission": None}
        async def handle_response(response):
            if "api/v2" in response.url and response.status == 200:
                try:
                    body = await response.json()
                    if isinstance(body, dict) and "mission" in body:
                        m = body["mission"]
                        if m and isinstance(m, str) and len(m) > 10:
                            if not mission_data["mission"]:
                                mission_data["mission"] = m
                except Exception:
                    pass

        page.on("response", handle_response)

        async def wait_for_mission(timeout_ms=10000):
            start = time.time()
            while not mission_data["mission"] and (time.time() - start) * 1000 < timeout_ms:
                try: await page.wait_for_timeout(100)
                except: return False
            return mission_data["mission"] is not None

        # ── Premier chargement ───────────────────────────────────────────────
        print(f"🌐 Ouverture de {level['url']}...")
        try:
            await page.goto(level["url"], wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(1000) # Stabilisation
        except Exception:
            pass
            
        print("🍪 Gestion popups...")
        try:
            accept_btn = page.locator("#onetrust-accept-btn-handler")
            if await accept_btn.count() > 0:
                await accept_btn.first.click()
        except: pass
        
        try: await page.keyboard.press("Escape")
        except: pass

        if not await wait_for_mission(5000):
            print("🔄 Mission non trouvée, rechargement...")
            await page.reload(wait_until="commit")
            await wait_for_mission(10000)

        # ── Loop ─────────────────────────────────────────────────────────────
        grid_count = 0
        while grid_count < num_grids:
            try:
                grid_count += 1
                print(f"\n{'─' * 50}")
                print(f"📊 Grille {grid_count}/{num_grids}")
                print(f"{'─' * 50}")
                
                t_start = time.time()

                if grid_count > 1:
                    mission_data["mission"] = None
                    print("🌐 Suivante...")
                    await page.reload(wait_until="commit")
                    await wait_for_mission(10000)

                if not mission_data["mission"]:
                    print("❌ Grille non reçue. Skip.")
                    continue

                mission = mission_data["mission"]
                t_capture = time.time() - t_start
                # print(f"✅ Capturée ({t_capture:.1f}s)")
                
                # Parsing robuste
                try:
                    board = mission_to_board(mission)
                except Exception as e:
                    print(f"❌ Erreur parsing mission: {e}")
                    continue

                empty_cells = [(r, c) for r in range(9) for c in range(9) if board[r][c] == 0]
                solved_board = [row[:] for row in board]
                
                if not solve(solved_board):
                    print("❌ Impossible de résoudre")
                    continue

                canvas_info = await get_canvas_info(page)
                if not canvas_info:
                    print("❌ Canvas introuvable")
                    continue

                # Remplissage
                if cdp:
                    await fill_grid_cdp_async(cdp, empty_cells, solved_board, canvas_info)
                else:
                    await fill_grid_playwright_async(page, empty_cells, solved_board, canvas_info)

                print(f"🛡️  Pubs bloquées : {blocked_count[0]}")
                mission_data["mission"] = None
                
                # Délai validation tournoi
                await asyncio.sleep(0.5)

            except Exception as e:
                print(f"⚠️ Erreur: {e}")
                if "TargetClosed" in str(e) or "closed" in str(e):
                    break
                await asyncio.sleep(1)
                continue

        print(f"\n🏆 Terminé ! {blocked_count[0]} pubs bloquées.")
        print("\n⏸️  Bot terminé. Le navigateur reste ouvert.")
        print("Appuyez sur Entrée dans ce terminal pour fermer le navigateur...")
        await asyncio.get_event_loop().run_in_executor(None, input)
        await browser.close()

def main():
    print("╔══════════════════════════════════════════╗")
    print("║   🧩  Auto-Sudoku Bot (Final Fix)  🧩    ║")
    print("╚══════════════════════════════════════════╝")
    
    print("\nNiveaux: 1.Facile 2.Moyen 3.Difficile 4.Expert 5.Maître 6.Extrême")
    choice = input("👉 Niveau (1-6) : ").strip()
    if choice not in LEVELS: choice = "6"
    
    nb = input("👉 Nombre de grilles (ex: 50) : ").strip()
    try: num = int(nb)
    except: num = 1
    
    try:
        asyncio.run(run_bot_async(choice, num))
    except KeyboardInterrupt:
        print("\nArrêt.")

if __name__ == "__main__":
    main()
