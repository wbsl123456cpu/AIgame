"""save 存档与经济单元测试。"""
from __future__ import annotations

from pathlib import Path

from game.inventory import Inventory, ItemDef
from game.save import (
    Stash,
    load_stash,
    merge_inventory,
    withdraw,
    stash_total_value,
    sell_all,
    can_afford,
    buy,
    commit_inventory,
)


def _defs() -> dict[str, ItemDef]:
    return {
        "scrap": ItemDef("scrap", "废金属", 0.1, 20, 50, False, None),
        "goldbar": ItemDef("goldbar", "金条", 1.5, 1, 2000, False, None),
    }


def _inv() -> Inventory:
    inv = Inventory()
    inv.add("scrap", 3, {"scrap": _defs()["scrap"]})
    return inv


def test_load_old_format(tmp_path: Path) -> None:
    path = tmp_path / "stash.json"
    path.write_text('{"scrap": 3}', encoding="utf-8")
    s = load_stash(path)
    assert s.gold == 0
    assert s.items == {"scrap": 3}


def test_load_new_format(tmp_path: Path) -> None:
    path = tmp_path / "stash.json"
    path.write_text('{"gold": 100, "items": {"scrap": 3}}', encoding="utf-8")
    s = load_stash(path)
    assert s.gold == 100
    assert s.items == {"scrap": 3}


def test_load_missing() -> None:
    assert load_stash(Path("/nonexistent/stash.json")) == Stash()


def test_sell_all() -> None:
    stash = Stash(gold=10, items={"scrap": 2, "goldbar": 1})
    result = sell_all(stash, _defs())
    assert result.gold == 10 + 2 * 50 + 2000
    assert result.items == {}
    assert stash.gold == 10  # 原对象不变


def test_buy_success() -> None:
    stash = Stash(gold=500, items={})
    result, ok = buy(stash, "medkit", 300)
    assert ok is True
    assert result.gold == 200
    assert result.items == {"medkit": 1}


def test_buy_insufficient() -> None:
    stash = Stash(gold=100, items={})
    result, ok = buy(stash, "medkit", 300)
    assert ok is False
    assert result is stash  # 金币不足返回原仓库
    assert stash.gold == 100
    assert stash.items == {}


def test_can_afford() -> None:
    assert can_afford(Stash(gold=300), 300) is True
    assert can_afford(Stash(gold=299), 300) is False


def test_withdraw() -> None:
    stash = Stash(gold=0, items={"scrap": 5})
    assert withdraw(stash, {"scrap": 2}) == Stash(gold=0, items={"scrap": 3})
    assert withdraw(stash, {"scrap": 5}) == Stash(gold=0, items={})


def test_merge_inventory() -> None:
    merged = merge_inventory(Stash(gold=0, items={"scrap": 2}), _inv())
    assert merged == Stash(gold=0, items={"scrap": 5})


def test_stash_total_value() -> None:
    assert stash_total_value(Stash(gold=999, items={"scrap": 3, "goldbar": 1}), _defs()) == 3 * 50 + 2000


def test_commit_inventory_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "stash.json"
    commit_inventory(path, _inv())
    s = load_stash(path)
    assert s.gold == 0
    assert s.items == {"scrap": 3}
    commit_inventory(path, _inv())  # 再次提交累加
    assert load_stash(path).items == {"scrap": 6}


def test_death_keeps_gold_and_stash() -> None:
    """死亡不写回仓库：开局取物后，金币与未带入物品保持不变。"""
    stash = Stash(gold=100, items={"scrap": 5})
    after_withdraw = withdraw(stash, {"scrap": 2})  # 开局从仓库取走 2
    assert after_withdraw.gold == 100
    assert after_withdraw.items == {"scrap": 3}
