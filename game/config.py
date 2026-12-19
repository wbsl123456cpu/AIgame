"""敌人与难度配置。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EnemyType:
    """一种敌人的数值模板。"""

    id: str
    max_hp: int
    damage: int
    move_speed_px: float
    attack_range_px: float
    attack_cooldown_s: float
    vision_range_px: float
    ranged: bool = False
    bullet_speed_px: float = 400.0


ENEMY_TYPES: dict[str, EnemyType] = {
    # 近战巡逻兵：血少、速度慢、近战
    "grunt": EnemyType("grunt", max_hp=40, damage=10, move_speed_px=64.0,
                       attack_range_px=32.0, attack_cooldown_s=1.0, vision_range_px=192.0),
    # 远程哨兵：血中、射程远、有冷却
    "sentinel": EnemyType("sentinel", max_hp=80, damage=15, move_speed_px=48.0,
                          attack_range_px=256.0, attack_cooldown_s=2.0, vision_range_px=320.0,
                          ranged=True, bullet_speed_px=400.0),
    # 精英追猎者：血高、速度快、视野大
    "elite": EnemyType("elite", max_hp=160, damage=25, move_speed_px=120.0,
                       attack_range_px=32.0, attack_cooldown_s=0.8, vision_range_px=384.0),
}

# 难度 → 敌人数量区间 + 各类型权重
DIFFICULTIES: dict[str, dict] = {
    "easy": {"count": (2, 3), "weights": {"grunt": 60, "sentinel": 40, "elite": 0}},
    "normal": {"count": (3, 4), "weights": {"grunt": 40, "sentinel": 35, "elite": 25}},
    "hard": {"count": (4, 5), "weights": {"grunt": 25, "sentinel": 40, "elite": 35}},
}

DEFAULT_DIFFICULTY = "normal"
