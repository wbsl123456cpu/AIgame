"""单局状态根：持有并协调玩家、敌人与世界。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from . import combat, extract
from .combat import Bullet
from .config import ENEMY_TYPES
from .enemy import Enemy
from .player import Player
from .world import World

if TYPE_CHECKING:
    from .inventory import ItemDef


@dataclass
class GameState:
    """一局游戏的根状态。"""

    player: Player = field(default_factory=Player)
    enemies: list[Enemy] = field(default_factory=list)
    world: World = field(default_factory=World)
    item_defs: dict[str, ItemDef] = field(default_factory=dict)
    time_s: float = 0.0
    extracted: bool = False
    failed: bool = False
    input_dir: tuple[float, float] = (0.0, 0.0)
    extract_time_s: float = 0.0
    extract_status: str = ""
    extracted_kind: Optional[str] = None
    bullets: list[Bullet] = field(default_factory=list)
    enemy_bullets: list[Bullet] = field(default_factory=list)
    events: list[str] = field(default_factory=list)

    def update(self, dt: float) -> None:
        """推进一帧：移动 -> 拾取 -> 子弹 -> 敌人 AI -> 死亡/撤离判定。"""
        if self.extracted or self.failed:
            return
        self.time_s += dt
        # 1) 移动（带障碍与边界碰撞）
        dx, dy = self.input_dir
        sx, sy = self.player.movement_delta(dx, dy, dt)
        self.player.position = self.world.move_with_collision(self.player.rect(), sx, sy)
        # 2) 碰到物资箱则拾取并入背包
        crate = self.world.crate_at(self.player.rect())
        if crate is not None:
            for item_id, count in crate.contents:
                self.player.inventory.add(item_id, count, self.item_defs)
            self.world.containers.remove(crate)
            self.events.append("pickup")
        max_x, max_y = self.world.bounds_px()
        # 3) 玩家子弹 → 敌人
        surviving: list[Bullet] = []
        for bullet in self.bullets:
            combat.step_bullet(bullet, dt)
            hit = next((e for e in self.enemies if not e.is_dead and combat.bullet_hits_enemy(bullet, e)), None)
            if hit is not None:
                hit.take_damage(bullet.damage)
                self.events.append("hit")
                continue
            if combat.bullet_offscreen(bullet, max_x, max_y):
                continue
            surviving.append(bullet)
        self.bullets = surviving
        # 4) 敌人 AI（可能发射子弹）+ 移除死亡敌人
        obstacles_px = [self.world.rect_px(r) for r in self.world.obstacles]
        for enemy in self.enemies:
            self.enemy_bullets.extend(enemy.update(dt, self.player, obstacles_px))
        dead = [e for e in self.enemies if e.is_dead]
        self.enemies = [e for e in self.enemies if not e.is_dead]
        if dead:
            self.events.append("enemy_death")
        # 5) 敌人子弹 → 玩家
        surviving_eb: list[Bullet] = []
        for bullet in self.enemy_bullets:
            combat.step_bullet(bullet, dt)
            if combat.bullet_hits_player(bullet, self.player):
                self.player.take_damage(combat.calculate_damage(bullet.damage, self.player.armor))
                continue
            if combat.bullet_offscreen(bullet, max_x, max_y):
                continue
            surviving_eb.append(bullet)
        self.enemy_bullets = surviving_eb
        # 6) 玩家死亡：背包清空，本局失败
        if self.player.is_dead:
            self.player.inventory.clear()
            self.failed = True
            self.events.append("player_death")
            return
        # 7) 撤离判定
        self.extract_time_s, zone, success, reason = extract.step(
            self.player, self.world, self.time_s, self.extract_time_s, dt
        )
        self.extract_status = reason
        if success:
            if zone is not None and zone.kind == "key":
                self.player.inventory.remove(zone.key_item, 1)  # 消耗钥匙
            self.extracted = True
            self.extracted_kind = zone.kind if zone is not None else "normal"
            self.events.append("extract")

    def spawn_enemies(self) -> None:
        """按世界刷新点、类型与巡逻路径生成敌人。"""
        s = self.world.tile_size_px
        for i, (tx, ty) in enumerate(self.world.enemy_spawns):
            type_id = self.world.enemy_types[i] if i < len(self.world.enemy_types) else "grunt"
            etype = ENEMY_TYPES.get(type_id, ENEMY_TYPES["grunt"])
            patrol_tiles = self.world.enemy_patrols[i] if i < len(self.world.enemy_patrols) else []
            patrol_px = [(float(x * s), float(y * s)) for x, y in patrol_tiles]
            self.enemies.append(
                Enemy.from_type(etype, position=(float(tx * s), float(ty * s)), patrol_path=patrol_px)
            )
