"""敌人：多类型实体与 AI 状态机（巡逻/发现/追击/攻击/死亡）。"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

from .combat import Bullet, calculate_damage, spawn_bullet
from .config import EnemyType
from .world import collide_and_slide, point_in_rect

if TYPE_CHECKING:
    from .player import Player

# 敌人碰撞体尺寸（像素，1 图块）
ENEMY_SIZE_PX: float = 32.0


class EnemyState(Enum):
    """敌人状态机状态。"""

    PATROL = "patrol"  # 巡逻
    DETECT = "detect"  # 发现
    CHASE = "chase"    # 追击
    ATTACK = "attack"  # 攻击
    DEAD = "dead"      # 死亡


def has_line_of_sight(
    a: tuple[float, float],
    b: tuple[float, float],
    obstacles: list[tuple[float, float, float, float]],
) -> bool:
    """a 到 b 的连线是否被障碍物阻挡（逐点采样）。"""
    dist = math.hypot(b[0] - a[0], b[1] - a[1])
    steps = max(1, int(dist / 8))
    for i in range(1, steps):
        t = i / steps
        x = a[0] + (b[0] - a[0]) * t
        y = a[1] + (b[1] - a[1]) * t
        for rect in obstacles:
            if point_in_rect((x, y), rect):
                return False
    return True


@dataclass
class Enemy:
    """敌人实体。数值来自 EnemyType（见 from_type）。"""

    id: str = "scavenger"
    max_hp: int = 60
    hp: int = 60
    damage: int = 10
    move_speed_px: float = 96.0
    attack_range_px: float = 32.0
    attack_cooldown_s: float = 1.0
    vision_range_px: float = 256.0
    lose_sight_time_s: float = 3.0
    detect_time_s: float = 0.2
    ranged: bool = False
    bullet_speed_px: float = 400.0
    position: tuple[float, float] = (0.0, 0.0)
    state: EnemyState = EnemyState.PATROL
    attack_timer: float = 0.0
    patrol_path: list[tuple[float, float]] = field(default_factory=list)
    _patrol_index: int = 0
    _sight_lost_time: float = 0.0
    _detect_elapsed: float = 0.0

    @classmethod
    def from_type(
        cls, t: EnemyType, position: tuple[float, float], patrol_path: list[tuple[float, float]]
    ) -> "Enemy":
        """按类型模板构造敌人。"""
        return cls(
            id=t.id,
            max_hp=t.max_hp,
            hp=t.max_hp,
            damage=t.damage,
            move_speed_px=t.move_speed_px,
            attack_range_px=t.attack_range_px,
            attack_cooldown_s=t.attack_cooldown_s,
            vision_range_px=t.vision_range_px,
            ranged=t.ranged,
            bullet_speed_px=t.bullet_speed_px,
            position=position,
            patrol_path=patrol_path,
        )

    def rect(self) -> tuple[float, float, float, float]:
        return (self.position[0], self.position[1], ENEMY_SIZE_PX, ENEMY_SIZE_PX)

    def center(self) -> tuple[float, float]:
        return (self.position[0] + ENEMY_SIZE_PX / 2, self.position[1] + ENEMY_SIZE_PX / 2)

    def take_damage(self, amount: int) -> None:
        self.hp = max(0, self.hp - amount)

    @property
    def is_dead(self) -> bool:
        return self.hp <= 0

    def _distance(self, a: tuple[float, float], b: tuple[float, float]) -> float:
        return math.hypot(a[0] - b[0], a[1] - b[1])

    def _can_see_player(
        self, player: Player, obstacles: list[tuple[float, float, float, float]]
    ) -> bool:
        if self._distance(self.center(), player.center()) > self.vision_range_px:
            return False
        return has_line_of_sight(self.center(), player.center(), obstacles)

    def _in_attack_range(self, player: Player) -> bool:
        return self._distance(self.center(), player.center()) <= self.attack_range_px

    def _move_towards(
        self, target: tuple[float, float], dt: float, obstacles: list[tuple[float, float, float, float]]
    ) -> None:
        dx = target[0] - self.position[0]
        dy = target[1] - self.position[1]
        length = math.hypot(dx, dy)
        if length <= 0:
            return
        step = self.move_speed_px * dt
        self.position = collide_and_slide(
            self.rect(), dx / length * step, dy / length * step, obstacles
        )

    def _patrol_step(self, dt: float, obstacles: list[tuple[float, float, float, float]]) -> None:
        if not self.patrol_path:
            return
        target = self.patrol_path[self._patrol_index]
        self._move_towards(target, dt, obstacles)
        if self._distance(self.position, target) < 2.0:
            self._patrol_index = (self._patrol_index + 1) % len(self.patrol_path)

    def update(
        self,
        dt: float,
        player: Player,
        obstacles: list[tuple[float, float, float, float]],
    ) -> list[Bullet]:
        """推进状态机一帧；返回本帧要发射的子弹（远程攻击用）。"""
        shots: list[Bullet] = []
        if self.is_dead:
            self.state = EnemyState.DEAD
            return shots
        self.attack_timer = max(0.0, self.attack_timer - dt)

        if self.state == EnemyState.PATROL:
            self._patrol_step(dt, obstacles)
            if self._can_see_player(player, obstacles):
                self.state = EnemyState.DETECT
                self._detect_elapsed = 0.0
        elif self.state == EnemyState.DETECT:
            if not self._can_see_player(player, obstacles):
                self.state = EnemyState.PATROL
                self._detect_elapsed = 0.0
                return shots
            self._detect_elapsed += dt
            if self._detect_elapsed >= self.detect_time_s:
                self.state = EnemyState.CHASE
                self._sight_lost_time = 0.0
        elif self.state == EnemyState.CHASE:
            self._move_towards(player.position, dt, obstacles)
            if self._in_attack_range(player):
                self.state = EnemyState.ATTACK
            elif not self._can_see_player(player, obstacles):
                self._sight_lost_time += dt
                if self._sight_lost_time >= self.lose_sight_time_s:
                    self.state = EnemyState.PATROL
                    self._sight_lost_time = 0.0
            else:
                self._sight_lost_time = 0.0
        elif self.state == EnemyState.ATTACK:
            if not self._in_attack_range(player):
                self.state = EnemyState.CHASE
            elif self.attack_timer <= 0.0:
                if self.ranged:
                    shots.append(
                        spawn_bullet(
                            self.center(), player.center(),
                            speed=self.bullet_speed_px, damage=self.damage,
                        )
                    )
                else:
                    player.take_damage(calculate_damage(self.damage, player.armor))
                self.attack_timer = self.attack_cooldown_s
        return shots
