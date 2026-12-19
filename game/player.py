"""玩家：属性、移动、体力、受伤与治疗。"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .inventory import Inventory

# 玩家碰撞体尺寸（像素，1 图块）
PLAYER_SIZE_PX: float = 32.0
# 移动速度（像素/秒 = 3 图块/秒 * 32px）
SPEED_PX_PER_S: float = 96.0


@dataclass
class Player:
    """玩家局内状态；上限值来自配置（TODO：加载玩家相关配置）。"""

    hp: int = 100
    max_hp: int = 100
    stamina: float = 100.0
    max_stamina: float = 100.0
    armor: int = 0
    max_load_kg: float = 20.0
    position: tuple[float, float] = (0.0, 0.0)  # 左上角像素坐标
    inventory: Inventory = field(default_factory=Inventory)

    def movement_delta(self, dx: float, dy: float, dt: float) -> tuple[float, float]:
        """本帧移动位移（方向归一化 × 速度 × dt）。"""
        length = math.hypot(dx, dy)
        if length > 0:
            dx, dy = dx / length, dy / length
        return (dx * SPEED_PX_PER_S * dt, dy * SPEED_PX_PER_S * dt)

    def move(self, dx: float, dy: float, dt: float) -> None:
        """按方向移动（不做碰撞，碰撞由上层处理）。"""
        sx, sy = self.movement_delta(dx, dy, dt)
        self.position = (self.position[0] + sx, self.position[1] + sy)

    def clamp_to_bounds(self, max_x: float, max_y: float) -> None:
        """把位置限制在地图边界内。"""
        x = min(max(0.0, self.position[0]), max_x - PLAYER_SIZE_PX)
        y = min(max(0.0, self.position[1]), max_y - PLAYER_SIZE_PX)
        self.position = (x, y)

    def rect(self) -> tuple[float, float, float, float]:
        return (self.position[0], self.position[1], PLAYER_SIZE_PX, PLAYER_SIZE_PX)

    def center(self) -> tuple[float, float]:
        return (self.position[0] + PLAYER_SIZE_PX / 2, self.position[1] + PLAYER_SIZE_PX / 2)

    def take_damage(self, amount: int) -> None:
        self.hp = max(0, self.hp - amount)

    def heal(self, amount: int) -> None:
        self.hp = min(self.max_hp, self.hp + amount)

    def set_sprint(self, enabled: bool) -> None:
        """切换疾跑状态（TODO：体力消耗与最低体力门槛）。"""
        raise NotImplementedError

    @property
    def is_dead(self) -> bool:
        return self.hp <= 0
