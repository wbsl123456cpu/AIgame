"""资源加载模块测试。"""
from __future__ import annotations

import assets


def test_root_is_project_dir() -> None:
    # ROOT 由 __file__ 推导，与 CWD 无关，指向项目根目录
    assert (assets.ROOT / "main.py").exists()
    assert (assets.ROOT / "game").is_dir()


def test_dirs_under_root() -> None:
    assert assets.SOUNDS_DIR == assets.ROOT / "assets" / "sounds"
    assert assets.IMAGES_DIR == assets.ROOT / "assets" / "images"


def test_save_dir_dev() -> None:
    # 开发环境（未冻结）下存档目录 = 项目根
    assert assets.save_dir() == assets.ROOT


def test_missing_resources_fallback() -> None:
    assets.init()
    # 无贴图文件 → get_image 返回 None（渲染层回退矩形）
    assert assets.get_image("player") is None
    assert assets.get_image("enemy") is None
    # 无音效文件 → play_sound 静默跳过，不崩溃
    assets.play_sound("shoot")
    assets.play_sound("hit")
    assets.play_sound("pickup")
    assets.play_sound("extract")
    assets.play_sound("player_death")
    assets.play_sound("enemy_death")
    assets.play_sound("nonexistent")
