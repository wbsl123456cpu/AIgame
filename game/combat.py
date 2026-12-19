"""战斗：伤害结算、子弹射击、敌人接触伤害。"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .world import point_in_rect, rects_overlap

if TYPE_CHECKING:
    from .player import Player
    from .enemy import Enemy

# 子弹参数
BULLET_SPEED_PX: float = 600.0
BULLET_DAMAGE: int = 25
BULLET_RADIUS: float = 4.0


@dataclass
class Bullet:
    """一颗飞行中的子弹。"""

    position: tuple[float, float]
    velocity: tuple[float, float]
    damage: int = BULLET_DAMAGE
    radius: float = BULLET_RADIUS


def calculate_damage(raw_damage: int, armor: int) -> int:
    """按护甲计算最终伤害（每点护甲 1% 减伤，向下取整且最低 1）。"""
    reduced = int(raw_damage * (1 - armor / 100))
    return max(1, reduced)


def spawn_bullet(
    origin: tuple[float, float],
    target: tuple[float, float],
    speed: float = BULLET_SPEED_PX,
    damage: int = BULLET_DAMAGE,
) -> Bullet:
    """从 origin 朝 target 方向生成一颗子弹。"""
    dx = target[0] - origin[0]
    dy = target[1] - origin[1]
    length = math.hypot(dx, dy) or 1.0
    return Bullet(
        position=origin,
        velocity=(dx / length * speed, dy / length * speed),
        damage=damage,
    )


def step_bullet(bullet: Bullet, dt: float) -> None:
    """移动子弹一帧。"""
    bullet.position = (
        bullet.position[0] + bullet.velocity[0] * dt,
        bullet.position[1] + bullet.velocity[1] * dt,
    )


def bullet_hits_enemy(bullet: Bullet, enemy: Enemy) -> bool:
    """子弹是否命中敌人（子弹圆心在敌人矩形内）。"""
    return point_in_rect(bullet.position, enemy.rect())


def bullet_hits_player(bullet: Bullet, player: Player) -> bool:
    """子弹是否命中玩家（子弹圆心在玩家矩形内）。"""
    return point_in_rect(bullet.position, player.rect())


def bullet_offscreen(bullet: Bullet, max_x: float, max_y: float) -> bool:
    """子弹是否飞出地图。"""
    x, y = bullet.position
    return x < 0 or y < 0 or x > max_x or y > max_y


def enemy_contact_damage(enemy: Enemy, player: Player) -> int:
    """敌人与玩家接触时的单次伤害（未接触返回 0）。"""
    if rects_overlap(enemy.rect(), player.rect()):
        return calculate_damage(enemy.damage, player.armor)
    return 0
