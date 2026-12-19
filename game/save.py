"""局外仓库存档与经济：金币、物资、买卖。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .inventory import Inventory, ItemDef


@dataclass
class Stash:
    """局外仓库：金币 + 物资。"""

    gold: int = 0
    items: dict[str, int] = field(default_factory=dict)


def load_stash(path: Path) -> Stash:
    """读取仓库 JSON → Stash；兼容旧扁平格式（金币默认 0）。"""
    if not path.exists():
        return Stash()
    try:
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return Stash()
    if not isinstance(data, dict):
        return Stash()
    # 新格式：{"gold": N, "items": {...}}
    if isinstance(data.get("items"), dict):
        return Stash(
            gold=int(data.get("gold", 0)),
            items={str(k): int(v) for k, v in data["items"].items()},
        )
    # 旧格式：扁平 dict {item_id: count}
    return Stash(gold=0, items={str(k): int(v) for k, v in data.items()})


def write_stash(path: Path, stash: Stash) -> None:
    """把仓库写入 JSON（先写临时文件再原子替换）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump({"gold": stash.gold, "items": stash.items}, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def merge_inventory(stash: Stash, inventory: Inventory) -> Stash:
    """把背包物资并入仓库，返回新仓库（不改原对象）。"""
    items = dict(stash.items)
    for item_id, count in inventory.counts().items():
        items[item_id] = items.get(item_id, 0) + count
    return Stash(gold=stash.gold, items=items)


def withdraw(stash: Stash, items: dict[str, int]) -> Stash:
    """从仓库取出指定物品（带入下一局），返回新仓库（不改原对象）。"""
    result = dict(stash.items)
    for item_id, count in items.items():
        remaining = result.get(item_id, 0) - count
        if remaining <= 0:
            result.pop(item_id, None)
        else:
            result[item_id] = remaining
    return Stash(gold=stash.gold, items=result)


def stash_total_value(stash: Stash, item_defs: dict[str, ItemDef]) -> int:
    """仓库物资总价值（不含金币）。"""
    total = 0
    for item_id, count in stash.items.items():
        if item_id in item_defs:
            total += item_defs[item_id].value * count
    return total


def sell_all(stash: Stash, item_defs: dict[str, ItemDef]) -> Stash:
    """出售全部物资换金币；返回新仓库（物资清空、金币累加）。"""
    return Stash(gold=stash.gold + stash_total_value(stash, item_defs), items={})


def can_afford(stash: Stash, price: int) -> bool:
    """金币是否足够。"""
    return stash.gold >= price


def buy(stash: Stash, item_id: str, price: int) -> tuple[Stash, bool]:
    """购买一件物品；金币不足返回 (原仓库, False)。"""
    if stash.gold < price:
        return stash, False
    items = dict(stash.items)
    items[item_id] = items.get(item_id, 0) + 1
    return Stash(gold=stash.gold - price, items=items), True


def commit_inventory(path: Path, inventory: Inventory) -> Stash:
    """读取仓库、并入背包、写回；返回合并后的仓库。"""
    stash = load_stash(path)
    merged = merge_inventory(stash, inventory)
    write_stash(path, merged)
    return merged
