"""GameState 集成测试：撤离、死亡、射击。"""
from __future__ import annotations

from game.combat import Bullet
from game.enemy import Enemy, EnemyState
from game.inventory import ItemDef
from game.player import Player
from game.state import GameState
from game.world import World


def _item_defs() -> dict[str, ItemDef]:
    return {"scrap": ItemDef("scrap", "废金属", 0.1, 20, 50, False, None)}


def test_extraction_success() -> None:
    world = World.build_default()
    state = GameState(
        player=Player(position=(45 * 32.0, 29 * 32.0)),
        world=world,
        item_defs=_item_defs(),
    )
    for _ in range(200):
        state.update(0.016)
    assert state.extracted is True


def test_player_death_clears_inventory() -> None:
    world = World.build_default()
    player = Player(position=(100.0, 100.0), hp=5)
    player.inventory.add("scrap", 3, _item_defs())
    enemy = Enemy(position=(100.0, 100.0), damage=10, state=EnemyState.ATTACK, attack_cooldown_s=0.0)
    state = GameState(player=player, world=world, enemies=[enemy], item_defs=_item_defs())
    state.update(0.016)
    assert state.failed is True
    assert player.inventory.total_items() == 0


def test_bullet_damages_and_kills_enemy() -> None:
    world = World.build_default()
    enemy = Enemy(position=(500.0, 500.0), hp=60)
    state = GameState(player=Player(), world=world, enemies=[enemy], item_defs=_item_defs())
    state.bullets.append(Bullet(position=enemy.center(), velocity=(0.0, 0.0), damage=25))
    state.update(0.016)
    assert enemy.hp == 35  # 60 - 25
    enemy.hp = 20
    state.bullets.append(Bullet(position=enemy.center(), velocity=(0.0, 0.0), damage=25))
    state.update(0.016)
    assert enemy.hp == 0
    assert enemy.is_dead is True
    assert enemy not in state.enemies
