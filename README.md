# 《酒鬼女神的酒诡》多功能修改器（PUKEY GODDESS SHOT TRICK / Drunken Goddess Reflux 中文修改器）

适用于单机游戏 **《酒鬼女神的酒诡》**（英文名 **Drunken Goddess Reflux** / 原名 **PUKEY GODDESS SHOT TRICK**，民间亦称《吐酒女神》《呕吐女神》，Steam AppID `4150720`，Unreal Engine 5.8.4）的轻量桌面中文辅助工具，集成了**实时内存修改、牌桌酒杯透视、挑战模式跳回合**与 **GVAS 存档编辑 / 全解锁 / 快照备份**功能。

> [!NOTE]
> 纯 Python **3.10+** 标准库（`tkinter` + `ctypes`）实现，**无需安装任何第三方依赖**，也不包含任何游戏本体资源文件。

![PUKEY GODDESS SHOT TRICK 多功能修改器界面预览](docs/preview.png)

## 环境要求与运行

- **系统**：Windows 10 / 11（64 位）
- **Python**：3.10 或更高版本（需包含标准库 `tkinter` / `tcl/tk` 组件，默认官方安装包已内置）
- **启动方式**：双击 `启动PUKEY修改器.bat`，或在目录中运行：

```bat
pyw trainer_app.py
```

> [!WARNING]
> **使用前建议先备份原存档**：修改磁盘 `.sav` 前请先退出游戏（避免游戏退出时回写覆盖）；也可以先用工具内置的「快照备份」功能打包原存档到 `snapshots/`，出错随时一键还原。

## 为什么游戏会「退出只能重来」？

检查游戏本地存档（`%USERPROFILE%\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\`）与二进制结构后可以看到：

- `GameData.sav`（故事模式）：只保存全局成长与探索状态（`SearchState`、`Coins`、`LP`、`ClearRoundIndex`、`GameLevel` 等），**不保存牌局中途回合 / 桌面杯子 / 双方当前酒量**。
- `ChallengeData.sav`（挑战模式）：默认只记录 `GameLevel`、`UnlockedDrinkIDs`、`SeenSkillRanks`、`bHasWonAgainstFam`、`AlcoholMax`、`Coins`、`Difficulty`、`LastSavedTime`，**没有持久保存中途回合数与绝技槽位**，退出就会重置挑战进度。

## 功能说明

1. **实时内存修改 & 跳回合**（启动游戏后点右上角「附加游戏进程」）
   - `[F1]` 锁定玩家醉酒度为 0（不醉不死）
   - `[F2]` 一击醉倒对手（将酒娘醉酒度拉到上限+1，或手动设为上限-1 下杯必倒）
   - `[F3]` 锁定生命 `LP` 不减
   - `[F4]` 锁定探索次数不减
   - `[F5]` 绝技零硬币消耗（`CoinUsedMultiplier = 0`）
   - `[F6]` 锁定本局酒量上限为 0（另有「本局上限归零」手动按钮，不改动永久存档成长）

     <details>
     <summary>用途说明（含隐藏结局剧透，点此展开）</summary>

     开着 `[F6]` 进入下一场新对局并在选杯阶段触发，可解锁结局 6《自我亵渎》/ `END_050`（不会覆盖 `GameData.sav` 永久成长）。

     </details>
   - 随时修改硬币、最大酒量、等级/经验、主动绝技次数、**当前回合 `CurrentRound` / `ClearedRound` / `GameLevel`**，以及内存 `SaveData` 的 `ChallengeBattleRound`
2. **桌面酒杯透视**
   - 扫描当前牌桌上的 `ABCS_Glass` 实例，显示放置者（玩家 / 酒娘）、饮品 ID、基础/最终/结算度数、TP、是否翻开，支持一键将全部酒杯标记为玩家已知（`bIsKnownToPlayer = 1`）。
3. **存档编辑 & 全解锁**（修改磁盘 `.sav` 前建议先退出游戏）
   - 直接编辑 `GameData.sav` / `ChallengeData.sav` 的数值、难度、`SearchState`、`AchievedEndingIDs`
   - 一键解锁：12 种饮品、18 种 V2 绝技（Rank 3）、54 种魂魄、3 种关键道具
   - 每次写入前自动在 `backups/` 保留带时间戳的原存档备份
4. **存档快照备份 / 还原**
   - 随时打包备份整套 `.sav` 到 `snapshots/`，支持一键还原。

## 目录结构

- `trainer_app.py` — Tkinter 桌面界面与热键主循环
- `ue_memory.py` — Win32 进程内存读写、AOB 特征码扫描与 UE 对象偏移读写
- `gvas_save.py` — 无损 UE GVAS（`.sav`）解析、编辑与快照备份/还原
- `game_data.py` — 饮品 / V2 绝技 / 魂魄 / 关键道具 / 难度常量定义
- `启动PUKEY修改器.bat` — 自动探测系统 `pyw` / `pythonw` 并启动界面
- `docs/preview.png` — 界面演示截图

## 适用版本与免责声明

- 本工具基于 Steam 版 **《酒鬼女神的酒诡》 / PUKEY GODDESS SHOT TRICK / Drunken Goddess Reflux（UE 5.8.4）** 实测编写；游戏后续更新若导致内存结构偏移变化，部分内存读取/修改功能可能失效，不保证长期随补丁跟进维护。
- 本项目仅供**单机游戏个人辅助、机制研究与存档备份**使用，请自行承担修改存档或内存带来的进度风险。
- 基于 [MIT License](LICENSE) 开源。
