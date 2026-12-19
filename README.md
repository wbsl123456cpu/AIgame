# 搜打撤（sou_da_che）

2D 俯视角「搜打撤（撤离射击）」最小可玩版。技术栈：Python 3.11 + pygame-ce + dataclass + JSON 配置。

## 项目简介

- 固定种子随机地图（障碍墙 + 物资箱 + 撤离点，可复现）
- 3 种敌人：近战巡逻兵 / 远程哨兵 / 精英追猎者，难度可调
- 多类型撤离点：普通（停留 3 秒）/ 限时（过期关闭）/ 需钥匙（消耗钥匙）
- 局外仓库 + 金币经济 + 商店（购买装备带入下一局）
- 音效与贴图（资源缺失时静默回退，不崩溃）

## 依赖安装

```bash
pip install -r requirements.txt        # 运行时依赖：pygame-ce
pip install pytest pyinstaller         # 测试与打包（可选）
```

## 运行

```bash
python main.py
```

## 测试

```bash
python -m pytest -q
```

## 打包（单文件、无控制台窗口）

```bash
pyinstaller --onefile --windowed --name sou_da_che \
  --add-data "assets:assets" \
  --add-data "config:config" \
  main.py
```

> Windows 下 `--add-data` 用分号分隔：`--add-data "assets;assets" --add-data "config;config"`。
> 也可直接用仓库内 spec 文件：`pyinstaller sou_da_che.spec`。
> 产物在 `dist/sou_da_che`（Windows 为 `dist/sou_da_che.exe`）。

## 打包成 Android APK（云端 GitHub Actions）

游戏已带触屏控制（本局左摇杆移动 + 右侧 FIRE 按钮射击，自动瞄准最近敌人；菜单用底部按钮）。

1. 把本项目推到一个 GitHub 仓库；
2. 推送后自动触发 `.github/workflows/build-apk.yml`，用 buildozer 在云端构建；
3. 在仓库 `Actions` 页下载 `sou_da_che-apk` 产物（debug APK，可直接侧载安装）。

也可在 Linux 本机构建：`buildozer android debug`（需 Android SDK/NDK，配置见 `buildozer.spec`）。

> 说明：`buildozer.spec` 默认用 p4a 自带的 `pygame` recipe（构建的是 pygame 2.1.0，非 pygame-ce）；本项目只用核心 API，运行正常。需要真 pygame-ce 时按 spec 内注释切换到本地 recipe（`p4a-recipes/`）。字体已自带 `assets/font.ttf`（Android 上 pygame 默认字体不可用，必须自带）。

## 操作说明

- **菜单（仓库/商店）**：`↑/↓` 移动光标，`←/→` 调整带入数量，`F` 出售全部，`Tab` 切换商店，`Enter` 开始游戏/购买，`Esc` 退出。
- **本局**：`WASD` 或方向键移动，鼠标左键射击，走到撤离点并停留即可撤离。
- **触屏（安卓）**：本局左摇杆移动、右侧 FIRE 按钮射击（自动瞄准最近敌人）；菜单用底部按钮导航/确认。

## 存档位置

- 开发运行时：项目根目录 `saves/stash.json`
- 打包后：可执行文件同目录 `saves/stash.json`

## 已知限制

- 无寻路：敌人直线追击，会被墙挡住
- 无动画 / 粒子 / 复杂特效；贴图缺失回退纯色矩形，音效缺失静默跳过
- 菜单与撤离提示用 ASCII 文本（避免无中文字体时显示乱码）
- 单地图、每局固定种子；跨局只保存仓库，不保存进度
