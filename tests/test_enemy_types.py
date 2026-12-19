"""敌人类型与难度生成测试。"""
from __future__ import annotations

from game.config import DIFFICULTIES, ENEMY_TYPES
from game.enemy import Enemy, EnemyState
from game.player import Player
from game.world import GenConfig, generate_world, rects_overlap


def test_three_enemy_types_configured() -> None:
    assert set(ENEMY_TYPES.keys()) == {"grunt", "sentinel", "elite"}
    # 三种敌人（视野, 射程, 伤害, 速度）各不相同
    stats = {
        (t.vision_range_px, t.attack_range_px, t.damage, t.move_speed_px)
        for t in ENEMY_TYPES.values()
    }
    assert len(stats) == 3


def test_enemy_types_distinct_stats() -> None:
    grunt = ENEMY_TYPES["grunt"]
    sentinel = ENEMY_TYPES["sentinel"]
    elite = ENEMY_TYPES["elite"]
    assert sentinel.ranged is True and grunt.ranged is False and elite.ranged is False
    assert sentinel.attack_range_px > grunt.attack_range_px       # 射程远
    assert elite.max_hp > sentinel.max_hp > grunt.max_hp          # 血高
    assert elite.move_speed_px > grunt.move_speed_px              # 快
    assert elite.vision_range_px > grunt.vision_range_px          # 视野大


def test_same_seed_same_enemy_distribution() -> None:
    a = generate_world(GenConfig(seed=9), {})
    b = generate_world(GenConfig(seed=9), {})
    assert a.enemy_types == b.enemy_types
    assert a.enemy_spawns == b.enemy_spawns


def test_at_least_two_types_per_raid() -> None:
    for seed in (1, 2, 3, 4, 5):
        w = generate_world(GenConfig(seed=seed), {})
        assert len(set(w.enemy_types)) >= 2


def test_enemies_not_overlapping_and_away() -> None:
    w = generate_world(GenConfig(seed=13), {})
    sx, sy = w.player_spawns[0]
    zones = [z.rect for z in w.extraction_zones]
    pos = w.enemy_spawns
    assert len(pos) == len(set(pos))  # 位置互不相同（不重叠）
    for px, py in pos:
        assert not any(rects_overlap((px, py, 1, 1), o) for o in w.obstacles)
        assert max(abs(px - sx), abs(py - sy)) >= 2  # 不在出生点旁
        for zx, zy, zw, zh in zones:
            assert not (zx <= px < zx + zw and zy <= py < zy + zh)  # 不在撤离区


def test_ranged_enemy_shoots() -> None:
    sentinel = ENEMY_TYPES["sentinel"]
    enemy = Enemy.from_type(sentinel, position=(0.0, 0.0), patrol_path=[])
    enemy.state = EnemyState.ATTACK
    player = Player(position=(200.0, 0.0))  # 在 256 射程内
    shots = enemy.update(0.016, player, [])
    assert len(shots) == 1  # 发射一颗子弹
    assert enemy.attack_timer > 0  # 进入冷却


def test_melee_enemy_no_bullet() -> None:
    grunt = ENEMY_TYPES["grunt"]
    enemy = Enemy.from_type(grunt, position=(0.0, 0.0), patrol_path=[])
    enemy.state = EnemyState.ATTACK
    player = Player(position=(10.0, 0.0), hp=100)  # 近战范围内
    shots = enemy.update(0.016, player, [])
    assert len(shots) == 0  # 近战不发子弹
    assert player.hp == 90  # 直接扣血
