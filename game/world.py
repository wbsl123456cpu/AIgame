"""世界/地图：图块地图、碰撞、出生点、容器、撤离区、敌人刷新点、随机生成。"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

from .config import DEFAULT_DIFFICULTY, DIFFICULTIES

# 矩形统一为图块单位：(x, y, w, h)，左上原点，x 向右、y 向下
Rect = tuple[int, int, int, int]


def point_in_rect(point: tuple[float, float], rect: tuple[float, float, float, float]) -> bool:
    """点是否在矩形内（像素坐标）。"""
    px, py = point
    rx, ry, rw, rh = rect
    return rx <= px <= rx + rw and ry <= py <= ry + rh


def rects_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    """两个矩形是否相交（像素坐标）。"""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


@dataclass
class Container:
    """可搜刮容器 / 物资箱。"""

    id: str
    rect: Rect
    loot_table: str
    contents: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class ExtractionZone:
    """撤离区。kind: normal | timed | key。"""

    rect: Rect
    extract_time_s: float = 3.0
    kind: str = "normal"
    open_time_s: float = 60.0      # timed：开局后有效秒数
    key_item: str = "extract_key"  # key：所需钥匙


@dataclass
class World:
    """地图静态几何与实体点位。"""

    width: int = 48
    height: int = 32
    tile_size_px: int = 32
    player_spawns: list[tuple[int, int]] = field(default_factory=list)
    enemy_spawns: list[tuple[int, int]] = field(default_factory=list)
    enemy_patrols: list[list[tuple[int, int]]] = field(default_factory=list)
    enemy_types: list[str] = field(default_factory=list)
    obstacles: list[Rect] = field(default_factory=list)
    containers: list[Container] = field(default_factory=list)
    extraction_zones: list[ExtractionZone] = field(default_factory=list)

    def bounds_px(self) -> tuple[float, float]:
        return (self.width * self.tile_size_px, self.height * self.tile_size_px)

    def rect_px(self, rect: Rect) -> tuple[float, float, float, float]:
        x, y, w, h = rect
        s = self.tile_size_px
        return (x * s, y * s, w * s, h * s)

    def crate_at(self, player_rect: tuple[float, float, float, float]) -> Optional[Container]:
        for crate in self.containers:
            if rects_overlap(player_rect, self.rect_px(crate.rect)):
                return crate
        return None

    def is_walkable(self, x: float, y: float) -> bool:
        w, h = self.bounds_px()
        if x < 0 or y < 0 or x >= w or y >= h:
            return False
        for rect in self.obstacles:
            if point_in_rect((x, y), self.rect_px(rect)):
                return False
        return True

    def nearest_extraction(self, position: tuple[float, float]) -> tuple[float, float]:
        """返回最近撤离区中心像素坐标（无撤离区返回 (0,0)）。"""
        best = (0.0, 0.0)
        best_d: Optional[float] = None
        for zone in self.extraction_zones:
            x, y, w, h = self.rect_px(zone.rect)
            cx, cy = x + w / 2, y + h / 2
            d = math.hypot(cx - position[0], cy - position[1])
            if best_d is None or d < best_d:
                best_d = d
                best = (cx, cy)
        return best

    def move_with_collision(self, rect: tuple[float, float, float, float], dx: float, dy: float) -> tuple[float, float]:
        """带障碍与边界碰撞的移动；返回新左上角坐标。"""
        obstacles_px = [self.rect_px(r) for r in self.obstacles]
        return collide_and_slide(rect, dx, dy, obstacles_px, self.bounds_px())

    @classmethod
    def build_default(cls) -> World:
        """构造固定最小演示地图（供测试用，无随机）。"""
        world = cls(width=48, height=32, tile_size_px=32)
        world.player_spawns = [(1, 1)]
        world.enemy_spawns = [(12, 8)]
        world.containers = [
            Container(id="crate_01", rect=(24, 16, 1, 1), loot_table="", contents=[("scrap", 1)])
        ]
        world.extraction_zones = [ExtractionZone(rect=(45, 29, 3, 3), kind="normal", extract_time_s=3.0)]
        return world


# ---------------------------------------------------------------------------
# 随机地图生成
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GenConfig:
    """地图生成参数。"""

    seed: int
    width: int = 48
    height: int = 32
    player_spawn: tuple[int, int] = (2, 2)
    num_obstacles: int = 8
    obstacle_w: tuple[int, int] = (2, 5)
    obstacle_h: tuple[int, int] = (1, 3)
    num_crates: tuple[int, int] = (3, 5)
    extraction_min_dist: int = 22

    @classmethod
    def from_dict(cls, d: dict) -> "GenConfig":
        def pair(key: str, default: tuple[int, int]) -> tuple[int, int]:
            v = d.get(key)
            return default if v is None else (int(v[0]), int(v[1]))

        return cls(
            seed=int(d["seed"]),
            width=int(d.get("width", 48)),
            height=int(d.get("height", 32)),
            player_spawn=pair("player_spawn", (2, 2)),
            num_obstacles=int(d.get("num_obstacles", 8)),
            obstacle_w=pair("obstacle_w", (2, 5)),
            obstacle_h=pair("obstacle_h", (1, 3)),
            num_crates=pair("num_crates", (3, 5)),
            extraction_min_dist=int(d.get("extraction_min_dist", 22)),
        )


DEFAULT_EXTRACT_CFG = {
    "types": ["normal", "timed", "key"],
    "extract_time_s": 3.0,
    "timed_open_s": 60.0,
    "key_item": "extract_key",
}


def _overlaps_any(rect: Rect, rects: list[Rect], margin: int = 0) -> bool:
    if margin:
        x, y, w, h = rect
        rect = (x - margin, y - margin, w + 2 * margin, h + 2 * margin)
    return any(rects_overlap(rect, r) for r in rects)


def _random_free_tile(rng: random.Random, cfg: GenConfig, obstacles: list[Rect], occupied: list[Rect]) -> Optional[tuple[int, int]]:
    for _ in range(200):
        x = rng.randint(1, cfg.width - 2)
        y = rng.randint(1, cfg.height - 2)
        rect = (x, y, 1, 1)
        if _overlaps_any(rect, obstacles, margin=0):
            continue
        if _overlaps_any(rect, occupied, margin=0):
            continue
        return (x, y)
    return None


def _place_extraction_rect(rng: random.Random, cfg: GenConfig, obstacles: list[Rect], spawn_rect: Rect, taken: list[Rect]) -> Rect:
    """随机放一个 3×3 撤离区，远离出生点、不压障碍、不与已放撤离区重叠。"""
    for _ in range(300):
        x = rng.randint(1, cfg.width - 4)
        y = rng.randint(1, cfg.height - 4)
        rect = (x, y, 3, 3)
        if _overlaps_any(rect, obstacles, margin=1):
            continue
        if _overlaps_any(rect, taken, margin=2):
            continue
        cx = x + 1.5
        cy = y + 1.5
        sx = spawn_rect[0] + 0.5
        sy = spawn_rect[1] + 0.5
        if math.hypot(cx - sx, cy - sy) >= cfg.extraction_min_dist:
            return rect
    for cx, cy in ((cfg.width - 4, cfg.height - 4), (cfg.width - 4, 1), (1, cfg.height - 4)):
        rect = (cx, cy, 3, 3)
        if not _overlaps_any(rect, obstacles, margin=0) and not _overlaps_any(rect, taken, margin=2):
            return rect
    return (cfg.width - 4, cfg.height - 4, 3, 3)


def _place_enemy(
    rng: random.Random, cfg: GenConfig, obstacles: list[Rect], avoid: list[Rect]
) -> tuple[tuple[int, int], list[tuple[int, int]]]:
    """随机放敌人：巡逻方块无障碍，本体与出生点/撤离区/其他敌人保持距离。"""
    area = 4
    for _ in range(300):
        x = rng.randint(1, cfg.width - 1 - area)
        y = rng.randint(1, cfg.height - 1 - area)
        if _overlaps_any((x, y, area, area), obstacles, margin=0):
            continue
        if _overlaps_any((x, y, 1, 1), avoid, margin=2):
            continue
        patrol = [(x, y), (x + area - 1, y), (x + area - 1, y + area - 1), (x, y + area - 1)]
        return (x, y), patrol
    return (cfg.width // 2, cfg.height // 2), [(cfg.width // 2, cfg.height // 2)]


def _weighted_choice(rng: random.Random, weights: dict[str, int]) -> str:
    total = sum(weights.values())
    pick = rng.randint(1, total)
    for key, w in weights.items():
        pick -= w
        if pick <= 0:
            return key
    return next(iter(weights))


def _pick_enemy_types(rng: random.Random, difficulty_cfg: dict, count: int) -> list[str]:
    """按权重选 count 个敌人类型，保证至少 2 种（当 count>=2）。"""
    weights: dict[str, int] = difficulty_cfg["weights"]
    allowed = [k for k, w in weights.items() if w > 0]
    if count >= 2 and len(allowed) >= 2:
        first_two = rng.sample(allowed, 2)
        rest = [_weighted_choice(rng, weights) for _ in range(count - 2)]
        chosen = first_two + rest
        rng.shuffle(chosen)
        return chosen
    return [_weighted_choice(rng, weights) for _ in range(count)]


def roll_loot(rng: random.Random, table: dict) -> list[tuple[str, int]]:
    """按掉落表掷取物资，返回 [(item_id, count), ...]（已按 id 合并）。"""
    entries = table.get("entries", [])
    rolls = int(table.get("rolls", 1))
    if not entries:
        return []
    total = sum(int(e["weight"]) for e in entries)
    counts: dict[str, int] = {}
    for _ in range(rolls):
        pick = rng.randint(1, total)
        for e in entries:
            pick -= int(e["weight"])
            if pick <= 0:
                n = rng.randint(int(e["min"]), int(e["max"]))
                counts[e["item"]] = counts.get(e["item"], 0) + n
                break
    return sorted(counts.items())


def collide_and_slide(
    rect: tuple[float, float, float, float],
    dx: float,
    dy: float,
    obstacles: list[tuple[float, float, float, float]],
    bounds: Optional[tuple[float, float]] = None,
) -> tuple[float, float]:
    """轴分离移动：X、Y 分别尝试，遇到障碍或边界在该轴停止；返回新左上角。"""
    x, y, w, h = rect
    nx = x + dx
    if not any(rects_overlap((nx, y, w, h), o) for o in obstacles):
        x = nx
    ny = y + dy
    if not any(rects_overlap((x, ny, w, h), o) for o in obstacles):
        y = ny
    if bounds is not None:
        max_x, max_y = bounds
        x = min(max(0.0, x), max_x - w)
        y = min(max(0.0, y), max_y - h)
    return (x, y)


def generate_world(
    cfg: GenConfig,
    loot_tables: dict[str, dict],
    extract_cfg: Optional[dict] = None,
    difficulty: str = DEFAULT_DIFFICULTY,
) -> World:
    """按固定种子生成地图：障碍物、2 个不同类型撤离点、敌人、物资箱。"""
    if extract_cfg is None:
        extract_cfg = DEFAULT_EXTRACT_CFG
    rng = random.Random(cfg.seed)
    world = World(width=cfg.width, height=cfg.height, tile_size_px=32)
    world.player_spawns = [cfg.player_spawn]
    spawn_rect = (cfg.player_spawn[0], cfg.player_spawn[1], 1, 1)

    # 1) 障碍物
    obstacles: list[Rect] = []
    attempts = 0
    while len(obstacles) < cfg.num_obstacles and attempts < cfg.num_obstacles * 60:
        attempts += 1
        w = rng.randint(*cfg.obstacle_w)
        h = rng.randint(*cfg.obstacle_h)
        x = rng.randint(1, cfg.width - 1 - w)
        y = rng.randint(1, cfg.height - 1 - h)
        rect = (x, y, w, h)
        if _overlaps_any(rect, obstacles, margin=1):
            continue
        if _overlaps_any(rect, [spawn_rect], margin=2):
            continue
        obstacles.append(rect)
    world.obstacles = obstacles

    # 2) 撤离点：2 个不同类型
    kinds = list(extract_cfg.get("types", ["normal", "timed", "key"]))
    kinds = rng.sample(kinds, 2) if len(kinds) >= 2 else (kinds * 2)[:2]
    zones: list[ExtractionZone] = []
    taken: list[Rect] = []
    for kind in kinds:
        rect = _place_extraction_rect(rng, cfg, obstacles, spawn_rect, taken)
        zones.append(ExtractionZone(
            rect=rect,
            kind=kind,
            extract_time_s=float(extract_cfg.get("extract_time_s", 3.0)),
            open_time_s=float(extract_cfg.get("timed_open_s", 60.0)),
            key_item=str(extract_cfg.get("key_item", "extract_key")),
        ))
        taken.append(rect)
    world.extraction_zones = zones

    # 3) 敌人：数量与类型随难度变化，位置不重叠
    difficulty_cfg = DIFFICULTIES.get(difficulty, DIFFICULTIES[DEFAULT_DIFFICULTY])
    count = rng.randint(*difficulty_cfg["count"])
    type_ids = _pick_enemy_types(rng, difficulty_cfg, count)
    avoid: list[Rect] = [spawn_rect] + taken
    enemy_spawns: list[tuple[int, int]] = []
    enemy_patrols: list[list[tuple[int, int]]] = []
    enemy_types: list[str] = []
    for type_id in type_ids:
        tile, patrol = _place_enemy(rng, cfg, obstacles, avoid)
        enemy_spawns.append(tile)
        enemy_patrols.append(patrol)
        enemy_types.append(type_id)
        avoid.append((tile[0], tile[1], 1, 1))
    world.enemy_spawns = enemy_spawns
    world.enemy_patrols = enemy_patrols
    world.enemy_types = enemy_types

    # 4) 物资箱
    num_crates = rng.randint(*cfg.num_crates)
    occupied: list[Rect] = [spawn_rect] + taken + [(tx, ty, 1, 1) for tx, ty in enemy_spawns]
    table = loot_tables.get("crate", {})
    crates: list[Container] = []
    crate_attempts = 0
    while len(crates) < num_crates and crate_attempts < num_crates * 60:
        crate_attempts += 1
        tile = _random_free_tile(rng, cfg, obstacles, occupied)
        if tile is None:
            break
        contents = roll_loot(rng, table)
        rect = (tile[0], tile[1], 1, 1)
        crates.append(Container(id=f"crate_{len(crates)}", rect=rect, loot_table="crate", contents=contents))
        occupied.append(rect)
    world.containers = crates
    return world
