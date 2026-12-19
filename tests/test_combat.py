"""Combat 单元测试。"""
from __future__ import annotations

from game.combat import (
    Bullet,
    calculate_damage,
    spawn_bullet,
    bullet_hits_enemy,
    enemy_contact_damage,
)
from game.enemy import Enemy
from game.player import Player


def test_calculate_damage_no_armor() -> None:
    assert calculate_damage(10, 0) == 10


def test_calculate_damage_armor() -> None:
    assert calculate_damage(10, 30) == 7
    assert calculate_damage(10, 100) == 1


def test_spawn_bullet_direction() -> None:
    b = spawn_bullet((0.0, 0.0), (100.0, 0.0), speed=200.0)
    assert b.position == (0.0, 0.0)
    assert abs(b.velocity[0] - 200.0) < 1e-9
    assert abs(b.velocity[1]) < 1e-9


def test_bullet_hits_enemy() -> None:
    enemy = Enemy(position=(100.0, 100.0))
    assert bullet_hits_enemy(Bullet(position=enemy.center(), velocity=(0.0, 0.0)), enemy) is True
    assert bullet_hits_enemy(Bullet(position=(0.0, 0.0), velocity=(0.0, 0.0)), enemy) is False


def test_enemy_contact_damage() -> None:
    player = Player(position=(50.0, 50.0))
    enemy = Enemy(position=(50.0, 50.0), damage=10)
    assert enemy_contact_damage(enemy, player) == 10
    enemy.position = (500.0, 500.0)
    assert enemy_contact_damage(enemy, player) == 0
