"""随机地图生成与碰撞单元测试。"""
from __future__ import annotations

import math
import random

from game.enemy import Enemy, EnemyState
from game.player import Player
from game.world import GenConfig, World, generate_world, rects_overlap, roll_loot


LOOT = {
    "crate": {
        "rolls": 2,
        "entries": [
            {"item": "scrap", "weight": 60, "min": 1, "max": 3},
            {"item": "medkit", "weight": 25, "min": 1, "max": 1},
            {"item": "goldbar", "weight": 15, "min": 1, "max": 1},
        ],
    }
}


def _snapshot(world: World) -> tuple:
    return (
        tuple(world.obstacles),
        tuple((z.rect, z.kind) for z in world.extraction_zones),
        tuple(world.enemy_spawns),
        tuple(world.enemy_types),
        tuple((c.rect, tuple(c.contents)) for c in world.containers),
    )


def test_same_seed_same_map() -> None:
    a = _snapshot(generate_world(GenConfig(seed=42), LOOT))
    b = _snapshot(generate_world(GenConfig(seed=42), LOOT))
    assert a == b


def test_different_seed_different_map() -> None:
    a = _snapshot(generate_world(GenConfig(seed=1), LOOT))
    b = _snapshot(generate_world(GenConfig(seed=2), LOOT))
    assert a != b


def test_crate_count_in_range() -> None:
    w = generate_world(GenConfig(seed=5), LOOT)
    assert 3 <= len(w.containers) <= 5


def test_crates_do_not_overlap() -> None:
    w = generate_world(GenConfig(seed=7), LOOT)
    spawn = (w.player_spawns[0][0], w.player_spawns[0][1], 1, 1)
    zones = [z.rect for z in w.extraction_zones]
    for i, c in enumerate(w.containers):
        assert not any(rects_overlap(c.rect, o) for o in w.obstacles)
        assert not rects_overlap(c.rect, spawn)
        for zr in zones:
            assert not rects_overlap(c.rect, zr)
        for j in range(i):
            assert not rects_overlap(c.rect, w.containers[j].rect)


def test_extraction_far_from_spawn() -> None:
    cfg = GenConfig(seed=3, extraction_min_dist=20)
    w = generate_world(cfg, LOOT)
    sx, sy = w.player_spawns[0]
    for zone in w.extraction_zones:
        zx, zy, zw, zh = zone.rect
        dist = math.hypot((zx + zw / 2) - (sx + 0.5), (zy + zh / 2) - (sy + 0.5))
        assert dist >= cfg.extraction_min_dist


def test_roll_loot_deterministic() -> None:
    assert roll_loot(random.Random(9), LOOT["crate"]) == roll_loot(random.Random(9), LOOT["crate"])


def test_player_blocked_by_wall() -> None:
    world = World(width=20, height=20, tile_size_px=32)
    world.obstacles = [(6, 5, 1, 10)]  # 墙 x=192..224
    rect = (160.0, 160.0, 32.0, 32.0)  # 紧贴墙左侧
    assert world.move_with_collision(rect, 10.0, 0.0) == (160.0, 160.0)  # 撞墙被挡
    assert world.move_with_collision(rect, 0.0, -10.0) == (160.0, 150.0)  # 竖向可动


def test_enemy_blocked_by_wall() -> None:
    enemy = Enemy(position=(160.0, 160.0), state=EnemyState.CHASE, move_speed_px=100.0)
    player = Player(position=(300.0, 160.0))
    obstacle = (192.0, 160.0, 32.0, 320.0)  # 墙 x=192..224
    for _ in range(60):
        enemy.update(0.016, player, [obstacle])
    assert enemy.position[0] <= 160.0  # 未穿过墙
