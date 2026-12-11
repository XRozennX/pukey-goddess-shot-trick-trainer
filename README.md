# 《酒鬼女神的酒诡》多功能修改器（PUKEY GODDESS SHOT TRICK / Drunken Goddess Reflux 中文修改器）

适用于单机游戏 **《酒鬼女神的酒诡》**（英文名 **Drunken Goddess Reflux** / 原名 **PUKEY GODDESS SHOT TRICK**，民间亦称《吐酒女神》《呕吐女神》，Steam AppID `4150720`，Unreal Engine 5.8.4）的轻量桌面中文辅助工具，集成了**实时内存修改、牌桌酒杯透视、挑战模式跳回合**与 **GVAS 存档编辑 / 全解锁 / 快照备份**功能。

> [!NOTE]
> 纯 Python **3.10+** 标准库（`tkinter` + `ctypes`）实现，**无需安装任何第三方依赖**，也不包含任何游戏本体资源文件。

![PUKEY GODDESS SHOT TRICK 多功能修改器界面预览](docs/preview.png)

## 零基础 3 分钟上手教程（没用过 GitHub 也能看懂）

> **环境要求**：Windows 10 / 11（64 位） + Python 3.8 或更高版本（推荐 3.10+；官方安装包已自带图形界面组件 `tkinter`，全程**不需要**运行 `pip install` 或敲任何命令）。

### 第 1 步：下载并解压本工具

1. 在本页面右上角找到绿色的 **`<> Code`** 按钮，点开它。
2. 点击菜单最底部的 **`Download ZIP`**，把压缩包下载到电脑上。
3. 右键下载好的 `.zip` 文件，选择 **「全部解压缩」**（解压到桌面或任意普通文件夹）。
   - **注意**：一定要先解压出来，不要在压缩包预览窗口里直接双击脚本！

### 第 2 步：安装 Python（已经装过 3.10+ 可跳过）

1. 打开 [Python 官方 Windows 下载页](https://www.python.org/downloads/windows/)，下载最新的 **Windows installer (64-bit)**。
2. 双击安装包后，先勾选窗口最底部的 **`Add python.exe to PATH`**，然后直接点 **`Install Now`** 一路装完即可。

### 第 3 步：双击启动，按你要用的功能操作

打开解压后的文件夹，直接双击 **`启动PUKEY修改器.bat`**（不会留黑框，会直接打开中文界面；也可以直接双击 **`trainer_app.py`**，或在目录里运行 `py trainer_app.py`）。

- **如果你要用「实时热键 F1–F6 / 跳回合 / 桌面酒杯透视」（第 1、2 页）**：
  1. **先启动游戏**，进到主界面或对局里；
  2. 点击修改器右上角的 **「附加游戏进程」**，左上角状态变成绿色 **`● 已附加游戏进程`** 就能直接用；
  3. 热键在游戏里直接按 `F1`–`F6` 生效；酒杯透视切到第 2 页，**每次发杯后**点「立即扫描桌面酒杯」即可。
- **如果你要用「存档编辑 / 图鉴全解锁 / 快照备份」（第 3、4 页）**：
  1. **先彻底退出游戏**（避免游戏关闭时把旧内存存档回写覆盖）；
  2. 建议先切到第 4 页点 **「创建当前存档快照」** 留一份保险；
  3. 再到第 3 页修改数值或一键全解锁，点保存后重新打开游戏即可生效。

> [!WARNING]
> **使用前建议先备份原存档**：修改磁盘 `.sav` 前请先退出游戏（避免游戏退出时回写覆盖）；工具写入磁盘存档前也会自动在 `backups/` 保留原档备份，或用第 4 页「快照备份」随时一键还原。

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

## 常见问题排查（FAQ）

<details>
<summary>1. 双击 <code>启动PUKEY修改器.bat</code> 弹出「Windows 已保护你的电脑」？</summary>

Windows 对从网上下载的未签名 `.bat` 脚本会默认弹 SmartScreen 提醒。点弹窗里的 **「更多信息」→「仍要运行」** 即可。本项目全部为纯文本 Python / 批处理源码，可以直接用记事本打开核对内容。

</details>

<details>
<summary>2. 双击脚本后提示找不到 Python 或没反应？</summary>

请确认已按上方「第 2 步」安装的是 **python.org 官方安装包**（不要用微软商店弹出的空壳），且安装时勾选了 **`Add python.exe to PATH`**。装完后重新双击 `启动PUKEY修改器.bat`；如仍打不开，可在文件夹地址栏输入 `cmd` 回车，再输入 `py trainer_app.py` 查看具体报错提示。

</details>

<details>
<summary>3. 点「附加游戏进程」提示找不到游戏进程 / 读写权限不足？</summary>

- 先确认游戏本体 **已经启动**（主菜单或局内均可）；
- 如果游戏以管理员权限启动，请关闭修改器后，右键 **`启动PUKEY修改器.bat`** 选择 **「以管理员身份运行」** 再试。

</details>

<details>
<summary>4. 切到「桌面酒杯透视」点扫描，列表是空的？</summary>

酒杯实例（`ABCS_Glass`）只有在**进入牌局并完成发杯后**才会生成在内存中。在大厅、剧情对话或尚未发杯时扫描为空属正常现象，发完杯后再点一次「立即扫描桌面酒杯」即可。

</details>

<details>
<summary>5. 改完第 3 页存档重新进游戏，数值/解锁没生效？</summary>

常见原因有两个：① 改存档时**没有先退出游戏**，游戏关闭时把旧存档又写回磁盘覆盖了；② **Steam 云存档**在启动游戏时把旧档顶回来了。建议先退出游戏 → 改完并保存 → 如仍被顶回，可在 Steam 游戏属性里临时关闭云同步，进游戏保存一次后再重新开启。

</details>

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
