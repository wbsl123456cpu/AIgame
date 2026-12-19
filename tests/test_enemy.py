"""Enemy AI 状态机单元测试。"""
from __future__ import annotations

from game.enemy import Enemy, EnemyState, has_line_of_sight
from game.player import Player


def test_patrol_moves_between_waypoints() -> None:
    enemy = Enemy(position=(0.0, 0.0), patrol_path=[(96.0, 0.0), (0.0, 0.0)])
    player = Player(position=(1000.0, 1000.0))  # 远处，看不到
    enemy.update(1.0, player, [])
    assert enemy.position == (96.0, 0.0)  # 到达第一个点
    enemy.update(1.0, player, [])
    assert enemy.position == (0.0, 0.0)  # 回到第二个点


def test_sees_player_transitions_to_chase() -> None:
    enemy = Enemy(position=(0.0, 0.0), detect_time_s=0.2)
    player = Player(position=(100.0, 0.0))  # 距离 100 < 视野 256
    enemy.update(0.016, player, [])
    assert enemy.state == EnemyState.DETECT
    enemy.update(0.1, player, [])
    assert enemy.state == EnemyState.DETECT
    enemy.update(0.1, player, [])
    assert enemy.state == EnemyState.CHASE


def test_chase_moves_towards_player() -> None:
    enemy = Enemy(position=(0.0, 0.0), state=EnemyState.CHASE)
    player = Player(position=(200.0, 0.0))
    enemy.update(0.5, player, [])
    assert enemy.position[0] > 0.0  # 朝玩家方向移动


def test_attack_within_range_and_cooldown() -> None:
    enemy = Enemy(position=(0.0, 0.0), state=EnemyState.ATTACK, damage=10)
    player = Player(position=(10.0, 0.0), hp=100)
    enemy.update(0.016, player, [])
    assert player.hp == 90
    enemy.update(0.016, player, [])  # 冷却中，不重复扣血
    assert player.hp == 90
    enemy.update(1.0, player, [])  # 冷却结束，再次扣血
    assert player.hp == 80


def test_returns_to_patrol_after_losing_sight() -> None:
    enemy = Enemy(
        position=(0.0, 0.0), state=EnemyState.CHASE, vision_range_px=100.0, lose_sight_time_s=1.0
    )
    player = Player(position=(1000.0, 1000.0))  # 超出视野
    for _ in range(70):  # 70 * 0.016 = 1.12s > 1.0s
        enemy.update(0.016, player, [])
    assert enemy.state == EnemyState.PATROL


def test_dead_enemy_does_nothing() -> None:
    enemy = Enemy(position=(0.0, 0.0), hp=0, state=EnemyState.CHASE)
    player = Player(position=(10.0, 0.0), hp=100)
    enemy.update(0.016, player, [])
    assert enemy.state == EnemyState.DEAD
    assert player.hp == 100  # 未攻击
    assert enemy.position == (0.0, 0.0)  # 未移动


def test_line_of_sight_blocked_by_obstacle() -> None:
    obstacle = (40.0, -8.0, 16.0, 48.0)  # 挡在连线中间
    assert has_line_of_sight((0.0, 0.0), (100.0, 0.0), [obstacle]) is False
    assert has_line_of_sight((0.0, 0.0), (100.0, 0.0), []) is True
