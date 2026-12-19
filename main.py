"""搜打撤（sou_da_che）入口：局外仓库/商店菜单 + 主循环 + 渲染。"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, cast

import pygame

import assets

from game import combat, save
from game.inventory import ItemDef
from game.player import Player
from game.state import GameState
from game.world import GenConfig, World, generate_world

CONFIG_DIR = assets.ROOT / "config"
SAVES_DIR = assets.save_dir() / "saves"
STASH_PATH = SAVES_DIR / "stash.json"
WINDOW_W, WINDOW_H = 960, 640
FPS = 60

BG_COLOR = (20, 20, 24)
WALL_COLOR = (120, 120, 132)
CRATE_COLOR = (210, 150, 60)
PLAYER_COLOR = (70, 130, 220)
ENEMY_COLOR = (220, 70, 70)
ENEMY_BULLET_COLOR = (240, 120, 60)
ENEMY_COLORS = {"grunt": (220, 90, 90), "sentinel": (200, 120, 220), "elite": (230, 50, 50)}
BULLET_COLOR = (240, 230, 120)
MENU_TEXT = (230, 230, 230)
MENU_HILIGHT = (90, 200, 150)
GOLD_COLOR = (240, 200, 60)
DIM_COLOR = (150, 150, 155)
BUTTON_COLOR = (60, 120, 90)
BUTTON_HILIGHT = (90, 200, 150)
# 撤离点配色：普通绿 / 限时橙 / 钥匙紫
ZONE_COLORS = {"normal": (90, 200, 100), "timed": (220, 180, 60), "key": (170, 120, 230)}
ZONE_STATUS_TEXT = {"closed": "EXTRACTION CLOSED", "need_key": "NEED KEY"}

# ---- 触屏虚拟控制（安卓）----
JOY_CENTER = (140, 500)   # 虚拟摇杆中心（窗口坐标）
JOY_RADIUS = 70
FIRE_CENTER = (820, 500)  # 射击按钮
FIRE_RADIUS = 60
MENU_TOUCH_ACTIONS = ["up", "down", "left", "right", "sell", "shop", "ok", "quit"]

_joy_finger: Optional[int] = None
_joy_dir: tuple[float, float] = (0.0, 0.0)

_FONTS: dict[int, pygame.font.Font] = {}
# Android 上 pygame 默认字体不可用，必须自带 .ttf（缺失时兜底默认字体）
_FONT_FILE = assets.ROOT / "assets" / "font.ttf"


def _font(size: int = 26) -> pygame.font.Font:
    if size not in _FONTS:
        try:
            _FONTS[size] = pygame.font.Font(str(_FONT_FILE), size)
        except (pygame.error, OSError):
            _FONTS[size] = pygame.font.Font(None, size)
    return _FONTS[size]


@dataclass
class Menu:
    """局外菜单（仓库 + 商店）状态。"""

    stash: save.Stash
    shop: list[tuple[str, int]] = field(default_factory=list)
    selected: dict[str, int] = field(default_factory=dict)
    cursor: int = 0
    screen: str = "stash"
    start_requested: bool = False
    message: str = ""

    def item_ids(self) -> list[str]:
        return sorted(self.stash.items.keys())

    def move(self, delta: int) -> None:
        if self.screen == "stash":
            max_row = len(self.item_ids())
        else:
            max_row = max(0, len(self.shop) - 1)
        self.cursor = max(0, min(max_row, self.cursor + delta))

    def adjust(self, item_id: str, delta: int) -> None:
        v = max(0, min(self.stash.items[item_id], self.selected.get(item_id, 0) + delta))
        if v:
            self.selected[item_id] = v
        else:
            self.selected.pop(item_id, None)


def load_config() -> dict[str, object]:
    """加载 config/*.json。"""
    def _read(name: str) -> dict:
        with (CONFIG_DIR / name).open(encoding="utf-8") as f:
            return json.load(f)

    items = _read("items.json")
    game = _read("game.json")
    loot = _read("loot_tables.json")
    shop = _read("shop.json")
    extract = _read("extraction.json")
    item_defs = {k: ItemDef(**v) for k, v in items.items()}
    shop_items = [(e["item"], int(e["price"])) for e in shop.get("items", [])]
    return {
        "item_defs": item_defs,
        "gen": GenConfig.from_dict(game),
        "loot_tables": loot,
        "shop": shop_items,
        "extract_cfg": extract,
        "difficulty": str(game.get("difficulty", "normal")),
    }


def new_game_state(config: dict[str, object], loadout: Optional[dict[str, int]] = None) -> GameState:
    """构造初始 GameState：随机地图 + 出生点玩家 + 物品定义 + 带入物资 + 敌人。"""
    gen = cast(GenConfig, config["gen"])
    loot = cast(dict, config["loot_tables"])
    extract_cfg = cast(dict, config["extract_cfg"])
    world = generate_world(gen, loot, extract_cfg, cast(str, config["difficulty"]))
    spawn = world.player_spawns[0] if world.player_spawns else (1, 1)
    s = world.tile_size_px
    player = Player(position=(float(spawn[0] * s), float(spawn[1] * s)))
    item_defs = cast(dict[str, ItemDef], config["item_defs"])
    if loadout:
        for item_id, count in loadout.items():
            player.inventory.add(item_id, count, item_defs)
    state = GameState(player=player, world=world, item_defs=item_defs)
    state.spawn_enemies()
    return state


def _scale_factor(world: World) -> tuple[float, float]:
    w, h = world.bounds_px()
    return (WINDOW_W / w, WINDOW_H / h)


def _to_world(pos: tuple[int, int], world: World) -> tuple[float, float]:
    sx, sy = _scale_factor(world)
    return (pos[0] / sx, pos[1] / sy)


def _touch_pos(px: float, py: float) -> tuple[float, float]:
    """把 FINGER 事件的归一化坐标转窗口像素。"""
    return (px * WINDOW_W, py * WINDOW_H)


def _in_circle(pos: tuple[float, float], center: tuple[int, int], radius: int) -> bool:
    return math.hypot(pos[0] - center[0], pos[1] - center[1]) <= radius


def _start_joystick(pos: tuple[float, float], finger_id: int) -> None:
    global _joy_finger
    if _joy_finger is not None:
        return  # 已有手指控制摇杆，忽略新手指
    _joy_finger = finger_id
    _update_joystick(pos)


def _stop_joystick() -> None:
    global _joy_finger, _joy_dir
    _joy_finger = None
    _joy_dir = (0.0, 0.0)


def _update_joystick(pos: tuple[float, float]) -> None:
    global _joy_dir
    dx = pos[0] - JOY_CENTER[0]
    dy = pos[1] - JOY_CENTER[1]
    length = math.hypot(dx, dy)
    _joy_dir = (0.0, 0.0) if length < 8 else (dx / length, dy / length)


def _fire_toward_nearest(state: GameState) -> None:
    """朝最近的活敌人射击；无敌人则向右。"""
    target: Optional[tuple[float, float]] = None
    best: Optional[float] = None
    for e in state.enemies:
        if not e.is_dead:
            d = math.hypot(e.center()[0] - state.player.center()[0], e.center()[1] - state.player.center()[1])
            if best is None or d < best:
                best = d
                target = e.center()
    if target is None:
        target = (state.player.center()[0] + 200.0, state.player.center()[1])
    state.bullets.append(combat.spawn_bullet(state.player.center(), target))
    assets.play_sound("shoot")


def _menu_button_rects() -> dict[str, pygame.Rect]:
    """菜单触屏按钮（底部一行）。"""
    labels = ["UP", "DN", "LT", "RT", "SELL", "SHOP", "OK", "EXIT"]
    bw, bh, gap = 95, 46, 12
    total = len(labels) * bw + (len(labels) - 1) * gap
    x0 = (WINDOW_W - total) // 2
    y = WINDOW_H - bh - 8
    return {a: pygame.Rect(x0 + i * (bw + gap), y, bw, bh)
            for i, (a, _l) in enumerate(zip(MENU_TOUCH_ACTIONS, labels))}


def _draw_touch_controls(screen: pygame.Surface) -> None:
    """本局触屏控制：左摇杆 + 右射击按钮。"""
    pygame.draw.circle(screen, (80, 80, 90), JOY_CENTER, JOY_RADIUS, 0)
    pygame.draw.circle(screen, (150, 150, 160), JOY_CENTER, JOY_RADIUS, 2)
    knob = (int(JOY_CENTER[0] + _joy_dir[0] * JOY_RADIUS * 0.5),
            int(JOY_CENTER[1] + _joy_dir[1] * JOY_RADIUS * 0.5))
    pygame.draw.circle(screen, (200, 200, 210), knob, 22, 0)
    pygame.draw.circle(screen, (120, 60, 60), FIRE_CENTER, FIRE_RADIUS, 0)
    pygame.draw.circle(screen, (200, 120, 120), FIRE_CENTER, FIRE_RADIUS, 3)
    label = _font(20).render("FIRE", True, (255, 255, 255))
    screen.blit(label, label.get_rect(center=FIRE_CENTER))


def _draw_menu_buttons(screen: pygame.Surface) -> None:
    """菜单触屏按钮。"""
    labels = {"up": "UP", "down": "DN", "left": "LT", "right": "RT",
              "sell": "SELL", "shop": "SHOP", "ok": "OK", "quit": "EXIT"}
    for action, rect in _menu_button_rects().items():
        pygame.draw.rect(screen, (70, 70, 80), rect)
        pygame.draw.rect(screen, (150, 150, 160), rect, 2)
        label = _font(20).render(labels[action], True, (255, 255, 255))
        screen.blit(label, label.get_rect(center=rect.center))


def handle_events(state: GameState) -> bool:
    """本局输入；返回 False 表示退出（QUIT / ESC）。"""
    global _joy_finger, _joy_dir
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            target = _to_world(event.pos, state.world)
            state.bullets.append(combat.spawn_bullet(state.player.center(), target))
            assets.play_sound("shoot")
        # 触屏（安卓）：左摇杆移动，右按钮射击（自动瞄准最近敌人）
        if event.type == pygame.FINGERDOWN:
            pos = _touch_pos(event.x, event.y)
            if _in_circle(pos, FIRE_CENTER, FIRE_RADIUS):
                _fire_toward_nearest(state)
            elif _in_circle(pos, JOY_CENTER, JOY_RADIUS):
                _start_joystick(pos, event.finger_id)
        elif event.type == pygame.FINGERMOTION:
            if event.finger_id == _joy_finger:
                _update_joystick(_touch_pos(event.x, event.y))
        elif event.type == pygame.FINGERUP:
            if event.finger_id == _joy_finger:
                _stop_joystick()
    if _joy_finger is not None:
        state.input_dir = _joy_dir
    else:
        keys = pygame.key.get_pressed()
        dx = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = int(keys[pygame.K_s] or keys[pygame.K_DOWN]) - int(keys[pygame.K_w] or keys[pygame.K_UP])
        state.input_dir = (float(dx), float(dy))
    return True


def update(state: GameState, dt: float) -> None:
    state.update(dt)


def _start_button_rect() -> pygame.Rect:
    return pygame.Rect(WINDOW_W // 2 - 110, 530, 220, 50)


def _menu_action(menu: Menu, action: str, item_defs: dict[str, ItemDef], stash_path: Path) -> None:
    """执行一个菜单动作（键盘与触屏共用）。"""
    if action == "shop":
        menu.screen = "shop" if menu.screen == "stash" else "stash"
        menu.cursor = 0
    elif action == "up":
        menu.move(-1)
    elif action == "down":
        menu.move(1)
    elif action == "left":
        if menu.screen == "stash":
            ids = menu.item_ids()
            if menu.cursor < len(ids):
                menu.adjust(ids[menu.cursor], -1)
    elif action == "right":
        if menu.screen == "stash":
            ids = menu.item_ids()
            if menu.cursor < len(ids):
                menu.adjust(ids[menu.cursor], 1)
    elif action == "sell":
        if menu.screen == "stash":
            menu.stash = save.sell_all(menu.stash, item_defs)
            save.write_stash(stash_path, menu.stash)
            menu.selected.clear()
            menu.message = "Sold all items."
    elif action == "ok":
        if menu.screen == "stash":
            if menu.cursor >= len(menu.item_ids()):
                menu.start_requested = True
        elif menu.cursor < len(menu.shop):
            item_id, price = menu.shop[menu.cursor]
            menu.stash, ok = save.buy(menu.stash, item_id, price)
            if ok:
                save.write_stash(stash_path, menu.stash)
                menu.message = f"Bought {item_id}."
            else:
                menu.message = "Not enough gold!"


def handle_menu_events(menu: Menu, item_defs: dict[str, ItemDef], stash_path: Path) -> bool:
    """菜单输入；返回 False 表示退出（QUIT / ESC）。"""
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
            if event.key == pygame.K_TAB:
                _menu_action(menu, "shop", item_defs, stash_path)
                continue
            if event.key in (pygame.K_UP, pygame.K_w):
                _menu_action(menu, "up", item_defs, stash_path)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                _menu_action(menu, "down", item_defs, stash_path)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                _menu_action(menu, "left", item_defs, stash_path)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                _menu_action(menu, "right", item_defs, stash_path)
            elif event.key == pygame.K_f:
                _menu_action(menu, "sell", item_defs, stash_path)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                _menu_action(menu, "ok", item_defs, stash_path)
        if event.type == pygame.FINGERDOWN:
            pos = _touch_pos(event.x, event.y)
            for action, rect in _menu_button_rects().items():
                if rect.collidepoint(pos):
                    if action == "quit":
                        return False
                    _menu_action(menu, action, item_defs, stash_path)
                    break
        elif event.type == pygame.FINGERUP:
            if event.finger_id == _joy_finger:
                _stop_joystick()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if menu.screen == "stash" and _start_button_rect().collidepoint(event.pos):
                menu.start_requested = True
    return True


def _scale(rect_px: tuple[float, float, float, float], world: World) -> tuple[int, int, int, int]:
    sx, sy = _scale_factor(world)
    x, y, w, h = rect_px
    return (round(x * sx), round(y * sy), round(w * sx), round(h * sy))


def _draw(screen: pygame.Surface, name: str, rect_px: tuple[float, float, float, float], world: World, color: tuple[int, int, int]) -> None:
    """贴图优先，缺失回退纯色矩形。"""
    r = _scale(rect_px, world)
    img = assets.get_image(name)
    if img is not None:
        screen.blit(pygame.transform.scale(img, (r[2], r[3])), (r[0], r[1]))
    else:
        pygame.draw.rect(screen, color, r)


def render(screen: pygame.Surface, state: GameState) -> None:
    """本局渲染：贴图优先、缺图回退矩形（墙、物资箱、撤离点、敌人、子弹、玩家）。"""
    screen.fill(BG_COLOR)
    world = state.world
    for rect in world.obstacles:
        _draw(screen, "obstacle", world.rect_px(rect), world, WALL_COLOR)
    for crate in world.containers:
        _draw(screen, "crate", world.rect_px(crate.rect), world, CRATE_COLOR)
    for zone in world.extraction_zones:
        color = ZONE_COLORS.get(zone.kind, ZONE_COLORS["normal"])
        rect = world.rect_px(zone.rect)
        _draw(screen, "extraction", rect, world, color)
        label = _font(14).render(zone.kind.upper(), True, (0, 0, 0))
        sx, sy = _scale_factor(world)
        cx = round((rect[0] + rect[2] / 2) * sx)
        cy = round((rect[1] + rect[3] / 2) * sy)
        screen.blit(label, (cx - label.get_width() // 2, cy - 8))
    for enemy in state.enemies:
        color = ENEMY_COLORS.get(enemy.id, ENEMY_COLOR)
        _draw(screen, "enemy", enemy.rect(), world, color)
    for bullet in state.bullets:
        r = bullet.radius
        rect = (bullet.position[0] - r, bullet.position[1] - r, r * 2, r * 2)
        pygame.draw.rect(screen, BULLET_COLOR, _scale(rect, world))
    for bullet in state.enemy_bullets:
        r = bullet.radius
        rect = (bullet.position[0] - r, bullet.position[1] - r, r * 2, r * 2)
        pygame.draw.rect(screen, ENEMY_BULLET_COLOR, _scale(rect, world))
    _draw(screen, "player", state.player.rect(), world, PLAYER_COLOR)
    if state.extract_status:
        msg = ZONE_STATUS_TEXT.get(state.extract_status, state.extract_status)
        screen.blit(_font().render(msg, True, (240, 90, 90)), (40, 40))
    _draw_touch_controls(screen)


def _render_stash_screen(screen: pygame.Surface, menu: Menu, item_defs: dict[str, ItemDef]) -> None:
    f = _font()
    total = save.stash_total_value(menu.stash, item_defs)
    screen.blit(f.render(f"Stash items (value {total})", True, MENU_TEXT), (40, 58))
    ids = menu.item_ids()
    y = 100
    for i, item_id in enumerate(ids):
        count = menu.stash.items[item_id]
        value = item_defs[item_id].value
        bring = menu.selected.get(item_id, 0)
        mark = ">" if i == menu.cursor else " "
        line = f"{mark} {item_id:<10} x{count:<4} value={value:<5} bring={bring}"
        color = MENU_HILIGHT if i == menu.cursor else MENU_TEXT
        screen.blit(f.render(line, True, color), (40, y))
        y += 30
    if not ids:
        screen.blit(f.render("(stash empty)", True, MENU_TEXT), (40, y))
    rect = _start_button_rect()
    on_button = menu.cursor >= len(ids)
    pygame.draw.rect(screen, BUTTON_HILIGHT if on_button else BUTTON_COLOR, rect)
    label = f.render("START GAME", True, (15, 15, 15))
    screen.blit(label, label.get_rect(center=rect.center))


def _render_shop_screen(screen: pygame.Surface, menu: Menu) -> None:
    f = _font()
    screen.blit(f.render("SHOP (Tab: back)", True, MENU_TEXT), (40, 58))
    y = 100
    for i, (item_id, price) in enumerate(menu.shop):
        mark = ">" if i == menu.cursor else " "
        affordable = menu.stash.gold >= price
        line = f"{mark} {item_id:<12} {price} gold"
        color = MENU_HILIGHT if i == menu.cursor else (MENU_TEXT if affordable else DIM_COLOR)
        screen.blit(f.render(line, True, color), (40, y))
        y += 30
    if not menu.shop:
        screen.blit(f.render("(no items in shop)", True, MENU_TEXT), (40, y))


def render_menu(screen: pygame.Surface, menu: Menu, item_defs: dict[str, ItemDef]) -> None:
    """局外菜单渲染：金币 + 仓库/商店 + 提示。"""
    screen.fill(BG_COLOR)
    f = _font()
    screen.blit(f.render(f"GOLD: {menu.stash.gold}", True, GOLD_COLOR), (40, 20))
    if menu.screen == "stash":
        _render_stash_screen(screen, menu, item_defs)
    else:
        _render_shop_screen(screen, menu)
    screen.blit(f.render(menu.message, True, MENU_HILIGHT), (40, 500))
    hint = "W/S: move   A/D: bring   F: sell   Tab: shop   Enter: start/buy   Esc: quit"
    screen.blit(f.render(hint, True, MENU_TEXT), (40, 470))
    _draw_menu_buttons(screen)


def main() -> None:
    """主入口：菜单场景 ↔ 本局场景。"""
    pygame.init()
    assets.init()
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
    pygame.display.set_caption("sou_da_che")
    clock = pygame.time.Clock()

    config = load_config()
    item_defs = cast(dict[str, ItemDef], config["item_defs"])
    shop_items = cast(list, config["shop"])

    stash = save.load_stash(STASH_PATH)
    menu = Menu(stash=stash, shop=shop_items)
    state: Optional[GameState] = None

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        if state is None:
            running = handle_menu_events(menu, item_defs, STASH_PATH)
            render_menu(screen, menu, item_defs)
            if menu.start_requested:
                _stop_joystick()
                stash = save.withdraw(menu.stash, menu.selected)
                save.write_stash(STASH_PATH, stash)
                state = new_game_state(config, loadout=menu.selected)
                menu.start_requested = False
        else:
            running = handle_events(state)
            update(state, dt)
            for ev in state.events:
                assets.play_sound(ev)
            state.events.clear()
            render(screen, state)
            if state.extracted:
                _stop_joystick()
                merged = save.commit_inventory(STASH_PATH, state.player.inventory)
                print(f"撤离成功！类型：{state.extracted_kind}，本局带回：{state.player.inventory.counts()}，金币：{merged.gold}，仓库：{merged.items}")
                state = None
                menu = Menu(stash=save.load_stash(STASH_PATH), shop=shop_items)
            elif state.failed:
                _stop_joystick()
                print("本局失败！背包已清空，局外金币与仓库不变。")
                state = None
                menu = Menu(stash=save.load_stash(STASH_PATH), shop=shop_items)
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
