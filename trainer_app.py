from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import traceback

APP_DIR = os.path.dirname(os.path.abspath(__file__))


def _report_fatal_error(stage: str, exc: BaseException):
    tb = traceback.format_exc()
    log_path = os.path.join(APP_DIR, "startup_error.log")
    header = (
        f"Stage: {stage}\n"
        f"Python: {sys.version}\n"
        f"Executable: {sys.executable}\n"
        f"CWD: {os.getcwd()}\n\n"
    )
    try:
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(header + tb)
    except Exception:
        log_path = "(日志写入失败)"

    msg = (
        f"修改器启动失败（{stage}）：\n"
        f"{type(exc).__name__}: {exc}\n\n"
        f"当前 Python: {sys.version.split()[0]}\n"
        f"详细错误已记录到：{log_path}\n\n"
        "常见排查：\n"
        "1. 请确认已将压缩包完整解压到普通文件夹；\n"
        "2. 请使用 python.org 官方安装包（勾选 tcl/tk）；\n"
        "3. 也可以在当前目录打开 cmd 运行 python trainer_app.py 查看完整输出。"
    )
    try:
        ctypes.windll.user32.MessageBoxW(0, msg, "PUKEY 修改器启动失败", 0x10)
    except Exception:
        print(header + tb, file=sys.stderr)


try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except Exception as _tk_err:
    if __name__ == "__main__":
        _report_fatal_error("加载图形界面组件 tkinter", _tk_err)
        raise SystemExit(1)
    raise

from game_data import (
    ALL_DRINK_IDS,
    ALL_KEY_ITEM_IDS,
    ALL_SKILL_ITEM_IDS,
    ALL_SOUL_IDS,
    DIFFICULTIES,
    SAVE_DIR_DEFAULT,
)
from gvas_save import (
    GVASDocument,
    create_snapshot,
    list_snapshots,
    restore_snapshot,
    unlock_all_drinks,
    unlock_all_keys,
    unlock_all_skills,
    unlock_all_souls,
)
from ue_memory import HotkeyTracker, UEMemoryClient, is_valid_ptr

BACKUP_DIR = os.path.join(APP_DIR, "backups")
SNAPSHOT_DIR = os.path.join(APP_DIR, "snapshots")

VK_F1 = 0x70
VK_F2 = 0x71
VK_F3 = 0x72
VK_F4 = 0x73
VK_F5 = 0x74
VK_F6 = 0x75


class PukeyTrainerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("PUKEY GODDESS SHOT TRICK 多功能修改器 (实时内存 + 存档编辑)")
        self.root.geometry("1000x835")
        self.root.minsize(920, 780)

        self.mem = UEMemoryClient()
        self.hotkeys = HotkeyTracker()
        self.save_dir = SAVE_DIR_DEFAULT
        self.current_sav_doc: GVASDocument | None = None

        self._setup_style()
        self._build_header()
        self._build_tabs()
        self._build_statusbar()

        self.load_sav_file()
        self.refresh_snapshots_list()
        self._tick_loop()

    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TFrame", background="#1e2028")
        style.configure("TLabelframe", background="#1e2028", foreground="#e6e8ef")
        style.configure("TLabelframe.Label", background="#1e2028", foreground="#7dd3fc", font=("Microsoft YaHei UI", 9, "bold"))
        style.configure("TLabel", background="#1e2028", foreground="#e6e8ef", font=("Microsoft YaHei UI", 9))
        style.configure("Muted.TLabel", background="#1e2028", foreground="#9aa3b2", font=("Microsoft YaHei UI", 8))
        style.configure("Warn.TLabel", background="#1e2028", foreground="#fbbf24", font=("Microsoft YaHei UI", 9))
        style.configure("TButton", font=("Microsoft YaHei UI", 9))
        style.configure("Accent.TButton", font=("Microsoft YaHei UI", 9, "bold"))
        style.configure("TCheckbutton", background="#1e2028", foreground="#e6e8ef", font=("Microsoft YaHei UI", 9))
        style.configure("TNotebook", background="#1e2028")
        style.configure("TNotebook.Tab", font=("Microsoft YaHei UI", 9, "bold"), padding=(12, 6))
        style.configure("Treeview", background="#252833", fieldbackground="#252833", foreground="#e6e8ef", rowheight=24)
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 9, "bold"))
        self.root.configure(bg="#1e2028")

    def _build_header(self):
        top = ttk.Frame(self.root, padding=(12, 10, 12, 6))
        top.pack(fill=tk.X)

        self.lbl_status = ttk.Label(top, text="● 未附加游戏进程", foreground="#f87171", font=("Microsoft YaHei UI", 10, "bold"))
        self.lbl_status.pack(side=tk.LEFT)

        btns = ttk.Frame(top)
        btns.pack(side=tk.RIGHT)

        self.var_hotkeys = tk.BooleanVar(value=True)
        ttk.Checkbutton(btns, text="全局热键 (F1~F6)", variable=self.var_hotkeys).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Button(btns, text="附加游戏进程", style="Accent.TButton", command=self.on_attach).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="刷新内存数值", command=self.refresh_memory_ui).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="打开存档目录", command=self.on_open_savedir).pack(side=tk.LEFT, padx=4)

    def _build_tabs(self):
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))

        self.tab_mem = ttk.Frame(self.nb, padding=10)
        self.tab_glass = ttk.Frame(self.nb, padding=10)
        self.tab_sav = ttk.Frame(self.nb, padding=10)
        self.tab_snap = ttk.Frame(self.nb, padding=10)

        self.nb.add(self.tab_mem, text=" 1. 实时内存修改 & 跳回合 ")
        self.nb.add(self.tab_glass, text=" 2. 桌面酒杯透视 ")
        self.nb.add(self.tab_sav, text=" 3. 存档编辑 & 全解锁 ")
        self.nb.add(self.tab_snap, text=" 4. 存档快照备份/还原 ")

        self._build_tab_memory()
        self._build_tab_glass()
        self._build_tab_save()
        self._build_tab_snapshots()

    def _build_statusbar(self):
        bar = ttk.Frame(self.root, padding=(12, 4, 12, 8))
        bar.pack(fill=tk.X)
        self.var_msg = tk.StringVar(value="就绪：可先在「存档编辑」修改/备份，或启动游戏后点「附加游戏进程」。")
        ttk.Label(bar, textvariable=self.var_msg, style="Muted.TLabel").pack(side=tk.LEFT)

    def set_msg(self, text: str):
        self.var_msg.set(text)

    # ---------------- TAB 1: MEMORY ----------------
    def _build_tab_memory(self):
        panes = ttk.Frame(self.tab_mem)
        panes.pack(fill=tk.BOTH, expand=True)
        panes.columnconfigure(0, weight=1)
        panes.columnconfigure(1, weight=1)

        left = ttk.Frame(panes)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        right = ttk.Frame(panes)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        # Left-Top: Freeze & Hotkeys
        lf_lock = ttk.LabelFrame(left, text="常用锁定与热键 (F1~F6)", padding=8)
        lf_lock.pack(fill=tk.X, pady=(0, 6))

        self.var_lock_alc0 = tk.BooleanVar(value=False)
        self.var_lock_lp = tk.BooleanVar(value=False)
        self.var_lock_search = tk.BooleanVar(value=False)
        self.var_lock_free_trick = tk.BooleanVar(value=False)
        self.var_lock_tp = tk.BooleanVar(value=False)
        self.var_lock_alcmax0 = tk.BooleanVar(value=False)

        ttk.Checkbutton(lf_lock, text="[F1] 锁定玩家醉酒度为 0（不醉不死）", variable=self.var_lock_alc0).pack(anchor="w", pady=1)
        ttk.Checkbutton(lf_lock, text="[F3] 锁定生命 LP 不减（保持满 LP）", variable=self.var_lock_lp).pack(anchor="w", pady=1)
        ttk.Checkbutton(lf_lock, text="[F4] 锁定探索次数不减（无限探索）", variable=self.var_lock_search).pack(anchor="w", pady=1)
        ttk.Checkbutton(lf_lock, text="[F5] 绝技零硬币消耗（CoinUsedMultiplier = 0）", variable=self.var_lock_free_trick, command=self.on_toggle_free_trick).pack(anchor="w", pady=1)
        ttk.Checkbutton(lf_lock, text="锁定玩家 TP 为 999", variable=self.var_lock_tp).pack(anchor="w", pady=1)
        ttk.Checkbutton(lf_lock, text="[F6] 锁定本局酒量上限=0（下轮选杯触发《自我亵渎》）", variable=self.var_lock_alcmax0).pack(anchor="w", pady=1)

        row_hk = ttk.Frame(lf_lock)
        row_hk.pack(fill=tk.X, pady=(5, 2))
        ttk.Button(row_hk, text="[F2] 一击醉倒对手(超上限)", command=lambda: self.on_ko_bartender(over=True)).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(row_hk, text="对手设为上限-1(下杯必倒)", command=lambda: self.on_ko_bartender(over=False)).pack(side=tk.LEFT)

        row_hk2 = ttk.Frame(lf_lock)
        row_hk2.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(row_hk2, text="玩家醉酒清零", command=self.on_zero_player_alc).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(row_hk2, text="本局上限归零(自我亵渎)", command=self.on_zero_player_alc_max).pack(side=tk.LEFT)

        row_hk3 = ttk.Frame(lf_lock)
        row_hk3.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(row_hk3, text="硬币 +1000", command=lambda: self.on_add_coins(1000)).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(row_hk3, text="硬币设为 99999", command=lambda: self.on_set_field("CurrentCoins", 99999)).pack(side=tk.LEFT)

        # Left-Bottom: Battle Live Values
        lf_battle = ttk.LabelFrame(left, text="当前战局实时数据（对局中有效）", padding=8)
        lf_battle.pack(fill=tk.BOTH, expand=True)

        self.var_battle_info = tk.StringVar(value="未进入对局或未附加进程")
        ttk.Label(lf_battle, textvariable=self.var_battle_info, style="Warn.TLabel").pack(anchor="w", pady=(0, 4))

        grid_b = ttk.Frame(lf_battle)
        grid_b.pack(fill=tk.X)

        self.mem_battle_vars = {}
        battle_specs = [
            ("player_alc", "玩家当前醉酒度", "set_p_alc"),
            ("player_alc_max", "玩家本局酒量上限", "set_p_alc_max"),
            ("player_tp", "玩家当前 TP", "set_p_tp"),
            ("fam_alc", "酒娘当前醉酒度", "set_f_alc"),
            ("fam_alc_max", "酒娘本局酒量上限", "set_f_alc_max"),
            ("coin_gain_mul", "硬币获取倍率 (默认1.0)", "set_gain_mul"),
            ("coin_use_mul", "绝技硬币消耗倍率 (默认1.0)", "set_use_mul"),
        ]
        for idx, (key, label, action) in enumerate(battle_specs):
            ttk.Label(grid_b, text=label).grid(row=idx, column=0, sticky="w", pady=2)
            v = tk.StringVar(value="-")
            self.mem_battle_vars[key] = v
            ent = ttk.Entry(grid_b, textvariable=v, width=14)
            ent.grid(row=idx, column=1, padx=6, pady=2)
            ttk.Button(grid_b, text="写入", width=7, command=lambda a=action, k=key: self.on_write_battle(a, k)).grid(row=idx, column=2, pady=2)

        # Right: Progress & Round Skip
        lf_prog = ttk.LabelFrame(right, text="进度 / 资源 / 回合跳转（内存 + SaveData）", padding=10)
        lf_prog.pack(fill=tk.BOTH, expand=True)

        self.mem_prog_vars = {}
        prog_specs = [
            ("CurrentCoins", "硬币 (Coins)"),
            ("CurrentLP", "当前生命 (CurrentLP)"),
            ("CurrentMaxLP", "最大生命 (MaxLP)"),
            ("CurrentAlcoholMax", "酒量上限 (AlcoholMax)"),
            ("PersistentAlcoholMaxBonus", "永久酒量上限加成"),
            ("CurrentPlayerLevel", "玩家等级 (PlayerLevel)"),
            ("CurrentTotalXP", "总经验 (TotalXP)"),
            ("InitialActiveTrickCount", "初始主动绝技次数"),
            ("InitialActiveTrickCountBonus", "主动绝技次数加成"),
            ("CurrentRound", "当前回合 (CurrentRound)"),
            ("ClearedRound", "已通关回合 (ClearedRound)"),
            ("CurrentGameLevel", "当前关卡阶段 (GameLevel 1~5)"),
            ("CurrentLevelWinCount", "当前阶段胜场数"),
            ("CurrentCanSearchCount", "当前剩余探索次数"),
            ("ChallengeBattleRound", "内存Save挑战回合 (ChallengeBattleRound)"),
            ("ChallengeMaxStartedInternalLevel", "内存Save挑战最高阶段"),
        ]
        grid_p = ttk.Frame(lf_prog)
        grid_p.pack(fill=tk.X)
        for idx, (key, label) in enumerate(prog_specs):
            ttk.Label(grid_p, text=label).grid(row=idx, column=0, sticky="w", pady=1)
            v = tk.StringVar(value="-")
            self.mem_prog_vars[key] = v
            ent = ttk.Entry(grid_p, textvariable=v, width=14)
            ent.grid(row=idx, column=1, padx=6, pady=1)
            ttk.Button(grid_p, text="写入", width=7, command=lambda k=key: self.on_write_prog_single(k)).grid(row=idx, column=2, pady=1)

        note_p = ttk.Label(
            lf_prog,
            text="说明：若挑战模式退出后进度丢失，重新开局后可在此直接修改 CurrentRound / GameLevel / Coins / AlcoholMax 跳回原进度。",
            style="Muted.TLabel",
            wraplength=420,
        )
        note_p.pack(anchor="w", pady=(8, 0))

    # ---------------- TAB 2: GLASS ESP ----------------
    def _build_tab_glass(self):
        top = ttk.Frame(self.tab_glass)
        top.pack(fill=tk.X, pady=(0, 8))

        ttk.Button(top, text="立即扫描桌面酒杯", style="Accent.TButton", command=self.refresh_glasses).pack(side=tk.LEFT, padx=(0, 8))
        self.var_auto_glass = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="自动刷新 (每0.8秒)", variable=self.var_auto_glass).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Button(top, text="游戏内标记全部酒杯为已知 (bIsKnownToPlayer=1)", command=self.on_reveal_glasses).pack(side=tk.LEFT)

        self.var_glass_summary = tk.StringVar(value="请在对局中点击「立即扫描桌面酒杯」。")
        ttk.Label(self.tab_glass, textvariable=self.var_glass_summary, style="Warn.TLabel").pack(anchor="w", pady=(0, 6))

        cols = ("idx", "placer", "drink_id", "asset", "alcohol", "final_alc", "result_alc", "tp", "opened", "known")
        self.tree_glass = ttk.Treeview(self.tab_glass, columns=cols, show="headings", height=18)
        headers = [
            ("idx", "#", 40),
            ("placer", "放置者", 95),
            ("drink_id", "饮品ID", 65),
            ("asset", "饮品资源名", 160),
            ("alcohol", "基础度数", 75),
            ("final_alc", "最终度数", 75),
            ("result_alc", "结算度数", 75),
            ("tp", "TP", 50),
            ("opened", "已翻开", 65),
            ("known", "玩家已知", 75),
        ]
        for cid, title, w in headers:
            self.tree_glass.heading(cid, text=title)
            self.tree_glass.column(cid, width=w, anchor="center")
        self.tree_glass.pack(fill=tk.BOTH, expand=True)

    # ---------------- TAB 3: SAVE EDITOR ----------------
    def _build_tab_save(self):
        top = ttk.Frame(self.tab_sav)
        top.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(top, text="选择存档文件:").pack(side=tk.LEFT)
        self.var_sav_file = tk.StringVar(value="GameData.sav")
        for fn, lbl in [("GameData.sav", "故事模式 (GameData.sav)"), ("ChallengeData.sav", "挑战模式 (ChallengeData.sav)")]:
            ttk.Radiobutton(top, text=lbl, value=fn, variable=self.var_sav_file, command=self.load_sav_file).pack(side=tk.LEFT, padx=8)
        ttk.Button(top, text="重新读取", command=self.load_sav_file).pack(side=tk.LEFT, padx=6)

        ttk.Label(
            self.tab_sav,
            text="提示：编辑 .sav 前建议先退出游戏（或退回标题前关闭游戏），避免游戏退出时旧内存覆盖存档。保存时会自动备份到 backups/。",
            style="Warn.TLabel",
        ).pack(anchor="w", pady=(0, 8))

        body = ttk.Frame(self.tab_sav)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)

        lf_fields = ttk.LabelFrame(body, text="基础字段 & 探索状态", padding=10)
        lf_fields.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self.sav_vars = {}
        sav_int_fields = [
            ("Coins", "硬币 (Coins)"),
            ("AlcoholMax", "酒量上限 (AlcoholMax)"),
            ("PersistentAlcoholMaxBonus", "永久上限加成"),
            ("LP", "剩余生命 (LP)"),
            ("PlayerLevel", "玩家等级 (PlayerLevel)"),
            ("TotalXP", "总经验 (TotalXP)"),
            ("InitialActiveTrickCount", "初始主动绝技次数"),
            ("ClearRoundIndex", "已通关回合 (ClearRoundIndex)"),
            ("GameLevel", "关卡阶段 (GameLevel 1~5)"),
            ("LevelWinCount", "当前阶段胜场 (LevelWinCount)"),
            ("ChallengeBattleRound", "挑战回合 (ChallengeBattleRound)"),
            ("ChallengeMaxStartedInternalLevel", "挑战最高内部阶段"),
        ]
        gf = ttk.Frame(lf_fields)
        gf.pack(fill=tk.X)
        for idx, (k, lbl) in enumerate(sav_int_fields):
            ttk.Label(gf, text=lbl).grid(row=idx, column=0, sticky="w", pady=2)
            v = tk.StringVar(value="")
            self.sav_vars[k] = v
            ttk.Entry(gf, textvariable=v, width=16).grid(row=idx, column=1, padx=6, pady=2)

        r_idx = len(sav_int_fields)
        ttk.Label(gf, text="难度 (Difficulty)").grid(row=r_idx, column=0, sticky="w", pady=2)
        self.sav_vars["Difficulty"] = tk.StringVar(value=DIFFICULTIES[0])
        ttk.Combobox(gf, textvariable=self.sav_vars["Difficulty"], values=DIFFICULTIES, width=22, state="readonly").grid(row=r_idx, column=1, padx=6, pady=2)

        r_idx += 1
        ttk.Label(gf, text="已达成结局ID (逗号分隔)").grid(row=r_idx, column=0, sticky="w", pady=2)
        self.sav_vars["AchievedEndingIDs"] = tk.StringVar(value="")
        ttk.Entry(gf, textvariable=self.sav_vars["AchievedEndingIDs"], width=24).grid(row=r_idx, column=1, padx=6, pady=2)

        # SearchState sub-box
        lf_search = ttk.LabelFrame(lf_fields, text="探索状态 (SearchState)", padding=8)
        lf_search.pack(fill=tk.X, pady=(8, 0))
        self.sav_search_inprog = tk.BooleanVar(value=False)
        self.sav_search_bardrink = tk.BooleanVar(value=False)
        self.sav_search_alc = tk.StringVar(value="0")
        self.sav_search_rem = tk.StringVar(value="4")
        self.sav_search_max = tk.StringVar(value="4")

        ttk.Checkbutton(lf_search, text="探索中 (bInProgress)", variable=self.sav_search_inprog).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(lf_search, text="已用酒吧特饮", variable=self.sav_search_bardrink).grid(row=0, column=1, sticky="w")
        ttk.Label(lf_search, text="探索酒量:").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(lf_search, textvariable=self.sav_search_alc, width=10).grid(row=1, column=1, sticky="w", pady=2)
        ttk.Label(lf_search, text="剩余探索次数:").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(lf_search, textvariable=self.sav_search_rem, width=10).grid(row=2, column=1, sticky="w", pady=2)
        ttk.Label(lf_search, text="最大探索次数:").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(lf_search, textvariable=self.sav_search_max, width=10).grid(row=3, column=1, sticky="w", pady=2)

        # Right side: Unlocks & Summary
        lf_unlock = ttk.LabelFrame(body, text="图鉴 / 绝技 / 道具一键解锁", padding=10)
        lf_unlock.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        self.var_unlock_drinks = tk.BooleanVar(value=False)
        self.var_unlock_skills = tk.BooleanVar(value=False)
        self.var_unlock_souls = tk.BooleanVar(value=False)
        self.var_unlock_keys = tk.BooleanVar(value=False)

        self.lbl_unlock_stats = ttk.Label(lf_unlock, text="", style="Muted.TLabel", justify=tk.LEFT)
        self.lbl_unlock_stats.pack(anchor="w", pady=(0, 8))

        ttk.Checkbutton(lf_unlock, text=f"解锁全部 {len(ALL_DRINK_IDS)} 种饮品 (UnlockedDrinkIDs)", variable=self.var_unlock_drinks).pack(anchor="w", pady=4)
        ttk.Checkbutton(lf_unlock, text=f"解锁并满级全部 {len(ALL_SKILL_ITEM_IDS)} 种绝技至 Rank 3", variable=self.var_unlock_skills).pack(anchor="w", pady=4)
        ttk.Checkbutton(lf_unlock, text=f"收集全部 {len(ALL_SOUL_IDS)} 种魂魄 (AcquiredSoulCounts)", variable=self.var_unlock_souls).pack(anchor="w", pady=4)
        ttk.Checkbutton(lf_unlock, text=f"获取全部 {len(ALL_KEY_ITEM_IDS)} 种关键道具 (白银/黄金/女神碎片)", variable=self.var_unlock_keys).pack(anchor="w", pady=4)

        ttk.Separator(lf_unlock, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=12)
        ttk.Label(
            lf_unlock,
            text="说明：ChallengeData.sav 原生不包含故事模式的绝技/魂魄字段，主要保存 Challenge 阶段、饮品与部分统计。若想在挑战模式跳过重复流程，建议先打入挑战模式后使用「Tab 1 实时修改器」直接调整参数与回合。",
            style="Muted.TLabel",
            wraplength=400,
        ).pack(anchor="w", pady=(0, 12))

        ttk.Button(lf_unlock, text="保存修改到当前 .sav 文件（自动备份原文件）", style="Accent.TButton", command=self.on_save_sav).pack(fill=tk.X, ipady=8)

    # ---------------- TAB 4: SNAPSHOTS ----------------
    def _build_tab_snapshots(self):
        top = ttk.Frame(self.tab_snap)
        top.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(top, text="快照备注:").pack(side=tk.LEFT)
        self.var_snap_note = tk.StringVar(value="")
        ttk.Entry(top, textvariable=self.var_snap_note, width=28).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="创建当前存档快照", style="Accent.TButton", command=self.on_create_snapshot).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="刷新列表", command=self.refresh_snapshots_list).pack(side=tk.LEFT, padx=4)

        cols = ("name", "mtime", "files")
        self.tree_snap = ttk.Treeview(self.tab_snap, columns=cols, show="headings", height=16)
        self.tree_snap.heading("name", text="快照名称")
        self.tree_snap.heading("mtime", text="创建时间")
        self.tree_snap.heading("files", text="包含存档")
        self.tree_snap.column("name", width=360)
        self.tree_snap.column("mtime", width=160, anchor="center")
        self.tree_snap.column("files", width=320)
        self.tree_snap.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        bot = ttk.Frame(self.tab_snap)
        bot.pack(fill=tk.X)
        ttk.Button(bot, text="还原选中快照（覆盖游戏存档前先备份）", style="Accent.TButton", command=self.on_restore_snapshot).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(bot, text="删除选中快照", command=self.on_delete_snapshot).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(bot, text="打开快照目录", command=self.on_open_snapdir).pack(side=tk.LEFT)

    # ---------------- ACTIONS: MEMORY ----------------
    def on_attach(self):
        try:
            info = self.mem.attach()
            self.lbl_status.config(text=f"● {info}", foreground="#4ade80")
            self.set_msg(info)
            self.refresh_memory_ui()
        except Exception as e:
            self.lbl_status.config(text="● 未附加游戏进程", foreground="#f87171")
            messagebox.showerror("附加失败", str(e))

    def _ensure_attached(self) -> bool:
        if not self.mem.attached:
            self.on_attach()
        return self.mem.attached

    def refresh_memory_ui(self):
        if not self.mem.attached:
            return
        try:
            self.mem.refresh_subsystems()
            prog = self.mem.read_progress_state()
            sm = self.mem.read_search_state()
            mg = self.mem.read_maingame_state()

            if prog:
                for k in (
                    "CurrentCoins",
                    "CurrentLP",
                    "CurrentMaxLP",
                    "CurrentAlcoholMax",
                    "PersistentAlcoholMaxBonus",
                    "CurrentPlayerLevel",
                    "CurrentTotalXP",
                    "InitialActiveTrickCount",
                    "InitialActiveTrickCountBonus",
                    "CurrentRound",
                    "ClearedRound",
                    "CurrentGameLevel",
                    "CurrentLevelWinCount",
                ):
                    self.mem_prog_vars[k].set(str(prog.get(k, "-")))
                smem = prog.get("_save_mem", {})
                self.mem_prog_vars["ChallengeBattleRound"].set(str(smem.get("ChallengeBattleRound", "-")))
                self.mem_prog_vars["ChallengeMaxStartedInternalLevel"].set(str(smem.get("ChallengeMaxStartedInternalLevel", "-")))

            if sm:
                self.mem_prog_vars["CurrentCanSearchCount"].set(str(sm.get("CurrentCanSearchCount", "-")))

            if mg and mg.get("player") and mg.get("bartender"):
                p = mg["player"]
                f = mg["bartender"]
                self.var_battle_info.set(
                    f"第 {mg['CurrentTurn']} 回合 | 玩家酒量 {p['AlcoholCurrent']}/{p['AlcoholMax']} | 酒娘酒量 {f['AlcoholCurrent']}/{f['AlcoholMax']}"
                )
                self.mem_battle_vars["player_alc"].set(str(p["AlcoholCurrent"]))
                self.mem_battle_vars["player_alc_max"].set(str(p["AlcoholMax"]))
                self.mem_battle_vars["player_tp"].set(str(p["TotalTP"]))
                self.mem_battle_vars["fam_alc"].set(str(f["AlcoholCurrent"]))
                self.mem_battle_vars["fam_alc_max"].set(str(f["AlcoholMax"]))
                self.mem_battle_vars["coin_gain_mul"].set(f"{mg['CoinGainedMultiplier']:.2f}")
                self.mem_battle_vars["coin_use_mul"].set(f"{mg['CoinUsedMultiplier']:.2f}")
            else:
                self.var_battle_info.set("当前不在牌局中（可能在主菜单/探索/剧情）")
        except Exception as e:
            self.set_msg(f"读取内存失败: {e}")

    def on_write_prog_single(self, key: str):
        if not self._ensure_attached():
            return
        try:
            val = int(self.mem_prog_vars[key].get().strip())
            if key == "CurrentCanSearchCount":
                self.mem.write_search_count(val)
            elif key in ("ChallengeBattleRound", "ChallengeMaxStartedInternalLevel"):
                self.mem.write_save_mem_field(key, val)
            else:
                self.mem.write_progress_field(key, val, sync_savedata=True)
            self.set_msg(f"已写入 {key} = {val}")
            self.refresh_memory_ui()
        except Exception as e:
            messagebox.showerror("写入失败", str(e))

    def on_set_field(self, key: str, val: int):
        if not self._ensure_attached():
            return
        try:
            self.mem.write_progress_field(key, val, sync_savedata=True)
            self.set_msg(f"已设置 {key} = {val}")
            self.refresh_memory_ui()
        except Exception as e:
            messagebox.showerror("写入失败", str(e))

    def on_add_coins(self, delta: int):
        if not self._ensure_attached():
            return
        try:
            prog = self.mem.read_progress_state()
            if not prog:
                raise RuntimeError("未找到 PlayerProgressSubsystem")
            new_val = prog["CurrentCoins"] + delta
            self.mem.write_progress_field("CurrentCoins", new_val, sync_savedata=True)
            self.set_msg(f"硬币 +{delta} -> {new_val}")
            self.refresh_memory_ui()
        except Exception as e:
            messagebox.showerror("操作失败", str(e))

    def on_zero_player_alc(self):
        if not self._ensure_attached():
            return
        try:
            mg = self.mem.read_maingame_state()
            if not mg or not mg.get("player"):
                raise RuntimeError("当前不在牌局中")
            self.mem.set_drinker_alcohol(mg["player"]["_status_ptr"], 0)
            self.set_msg("已将玩家当前醉酒度清零")
            self.refresh_memory_ui()
        except Exception as e:
            messagebox.showerror("操作失败", str(e))

    def on_zero_player_alc_max(self):
        if not self._ensure_attached():
            return
        try:
            mg = self.mem.read_maingame_state()
            if not mg or not mg.get("player"):
                raise RuntimeError("当前不在牌局中（可先勾选 [F6] 再进入下一场战斗）")
            p = mg["player"]
            self.mem.set_drinker_alcohol(p["_status_ptr"], p["AlcoholCurrent"], new_max=0)
            self.set_msg("已将玩家本局酒量上限设为 0（下次进入选杯界面将触发《自我亵渎》）")
            self.refresh_memory_ui()
        except Exception as e:
            messagebox.showerror("操作失败", str(e))

    def on_ko_bartender(self, over: bool = True):
        if not self._ensure_attached():
            return
        try:
            mg = self.mem.read_maingame_state()
            if not mg or not mg.get("bartender"):
                raise RuntimeError("当前不在牌局中")
            f = mg["bartender"]
            target = f["AlcoholMax"] + 1 if over else max(0, f["AlcoholMax"] - 1)
            self.mem.set_drinker_alcohol(f["_status_ptr"], target)
            self.set_msg(f"已设置酒娘醉酒度为 {target} (上限 {f['AlcoholMax']})")
            self.refresh_memory_ui()
        except Exception as e:
            messagebox.showerror("操作失败", str(e))

    def on_toggle_free_trick(self):
        if not self.mem.attached:
            return
        try:
            if self.var_lock_free_trick.get():
                self.mem.set_maingame_multipliers(used=0.0)
                self.set_msg("已开启绝技零硬币消耗 (CoinUsedMultiplier=0.0)")
            else:
                self.mem.set_maingame_multipliers(used=1.0)
                self.set_msg("已恢复绝技正常消耗 (CoinUsedMultiplier=1.0)")
            self.refresh_memory_ui()
        except Exception as e:
            self.set_msg(f"设置消耗倍率失败: {e}")

    def on_write_battle(self, action: str, key: str):
        if not self._ensure_attached():
            return
        try:
            mg = self.mem.read_maingame_state()
            if not mg:
                raise RuntimeError("当前不在牌局中")
            raw = self.mem_battle_vars[key].get().strip()
            if action == "set_p_alc" and mg.get("player"):
                self.mem.set_drinker_alcohol(mg["player"]["_status_ptr"], int(raw))
            elif action == "set_p_alc_max" and mg.get("player"):
                p = mg["player"]
                self.mem.set_drinker_alcohol(p["_status_ptr"], p["AlcoholCurrent"], new_max=int(raw))
            elif action == "set_p_tp" and mg.get("player"):
                self.mem.set_drinker_tp(mg["player"]["_status_ptr"], int(raw))
            elif action == "set_f_alc" and mg.get("bartender"):
                self.mem.set_drinker_alcohol(mg["bartender"]["_status_ptr"], int(raw))
            elif action == "set_f_alc_max" and mg.get("bartender"):
                f = mg["bartender"]
                self.mem.set_drinker_alcohol(f["_status_ptr"], f["AlcoholCurrent"], new_max=int(raw))
            elif action == "set_gain_mul":
                self.mem.set_maingame_multipliers(gained=float(raw))
            elif action == "set_use_mul":
                self.mem.set_maingame_multipliers(used=float(raw))
            self.set_msg(f"已更新战局数值 {key} = {raw}")
            self.refresh_memory_ui()
        except Exception as e:
            messagebox.showerror("写入失败", str(e))

    # ---------------- ACTIONS: GLASS ----------------
    def refresh_glasses(self):
        if not self._ensure_attached():
            return
        try:
            glasses = self.mem.scan_glasses()
            for item in self.tree_glass.get_children():
                self.tree_glass.delete(item)
            p_cnt = 0
            f_cnt = 0
            for idx, g in enumerate(glasses, 1):
                if g["placer"] == "玩家":
                    p_cnt += 1
                elif "酒娘" in g["placer"]:
                    f_cnt += 1
                self.tree_glass.insert(
                    "",
                    tk.END,
                    values=(
                        idx,
                        g["placer"],
                        g["drink_id"],
                        g["drink_asset"],
                        g["alcohol"],
                        g["final_alcohol"],
                        g["result_alcohol"],
                        g["tp"],
                        "是" if g["opened_to_player"] else "否",
                        "是" if g["known_to_player"] else "否",
                    ),
                )
            self.var_glass_summary.set(
                f"当前共扫描到 {len(glasses)} 个酒杯（玩家放 {p_cnt} / 酒娘放 {f_cnt} / 其他 {len(glasses) - p_cnt - f_cnt}）"
            )
        except Exception as e:
            self.set_msg(f"扫描酒杯失败: {e}")

    def on_reveal_glasses(self):
        if not self._ensure_attached():
            return
        try:
            cnt = self.mem.reveal_all_glasses()
            self.set_msg(f"已将 {cnt} 个酒杯的 bIsKnownToPlayer 设为 1")
            self.refresh_glasses()
        except Exception as e:
            messagebox.showerror("操作失败", str(e))

    # ---------------- ACTIONS: SAVE EDITOR ----------------
    def load_sav_file(self):
        fn = self.var_sav_file.get()
        path = os.path.join(self.save_dir, fn)
        if not os.path.exists(path):
            self.current_sav_doc = None
            self.set_msg(f"未找到存档文件: {path}")
            return
        try:
            doc = GVASDocument(path)
            self.current_sav_doc = doc
            for k in (
                "Coins",
                "AlcoholMax",
                "PersistentAlcoholMaxBonus",
                "LP",
                "PlayerLevel",
                "TotalXP",
                "InitialActiveTrickCount",
                "ClearRoundIndex",
                "GameLevel",
                "LevelWinCount",
                "ChallengeBattleRound",
                "ChallengeMaxStartedInternalLevel",
            ):
                val = doc.get_val(k, "")
                self.sav_vars[k].set("" if val == "" else str(val))

            diff = doc.get_val("Difficulty", DIFFICULTIES[0])
            self.sav_vars["Difficulty"].set(diff if diff in DIFFICULTIES else DIFFICULTIES[0])
            endings = doc.get_val("AchievedEndingIDs", [])
            self.sav_vars["AchievedEndingIDs"].set(", ".join(str(x) for x in endings))

            ss = doc.get_search_state()
            self.sav_search_inprog.set(bool(ss.get("bInProgress", False)))
            self.sav_search_bardrink.set(bool(ss.get("bBarDrinkUsed", False)))
            self.sav_search_alc.set(str(ss.get("PlayerAlcohol", 0)))
            self.sav_search_rem.set(str(ss.get("RemainingSearchCount", 4)))
            self.sav_search_max.set(str(ss.get("MaxSearchCount", 4)))

            drinks_cnt = len(doc.get_val("UnlockedDrinkIDs", []))
            skills_cnt = len(doc.get_val("SkillItemRanks", {}).get("items", []))
            souls_cnt = len(doc.get_val("AcquiredSoulCounts", {}).get("items", []))
            keys_cnt = len(doc.get_val("OwnedKeyItemIDs", []))
            self.lbl_unlock_stats.config(
                text=f"当前已读取 {fn}：\n• 已解锁饮品: {drinks_cnt}/{len(ALL_DRINK_IDS)} | 已拥有绝技Rank: {skills_cnt}/{len(ALL_SKILL_ITEM_IDS)}\n• 已收集魂魄: {souls_cnt}/{len(ALL_SOUL_IDS)} | 关键道具: {keys_cnt}/{len(ALL_KEY_ITEM_IDS)}"
            )
            self.set_msg(f"已加载存档 {fn}")
        except Exception as e:
            messagebox.showerror("读取存档失败", str(e))

    def on_save_sav(self):
        if not self.current_sav_doc:
            messagebox.showwarning("未加载存档", "请先确保对应 .sav 文件存在。")
            return
        try:
            doc = self.current_sav_doc
            for k in (
                "Coins",
                "AlcoholMax",
                "PersistentAlcoholMaxBonus",
                "LP",
                "PlayerLevel",
                "TotalXP",
                "InitialActiveTrickCount",
                "ClearRoundIndex",
                "GameLevel",
                "LevelWinCount",
                "ChallengeBattleRound",
                "ChallengeMaxStartedInternalLevel",
            ):
                txt = self.sav_vars[k].get().strip()
                if txt != "":
                    doc.set_or_add_int(k, int(txt))

            if doc.get_prop("Difficulty") is not None or self.var_sav_file.get() == "ChallengeData.sav":
                doc.set_enum("Difficulty", self.sav_vars["Difficulty"].get())

            end_txt = self.sav_vars["AchievedEndingIDs"].get().strip()
            if end_txt or doc.get_prop("AchievedEndingIDs") is not None:
                e_list = [int(x.strip()) for x in end_txt.split(",") if x.strip()]
                doc.set_or_add_int_array("AchievedEndingIDs", e_list)

            if doc.get_prop("SearchState") is not None or self.var_sav_file.get() == "GameData.sav":
                doc.set_search_state(
                    b_in_progress=self.sav_search_inprog.get(),
                    player_alcohol=int(self.sav_search_alc.get().strip() or "0"),
                    remaining_search=int(self.sav_search_rem.get().strip() or "4"),
                    max_search=int(self.sav_search_max.get().strip() or "4"),
                    b_bar_drink_used=self.sav_search_bardrink.get(),
                )

            if self.var_unlock_drinks.get():
                unlock_all_drinks(doc)
            if self.var_unlock_skills.get():
                unlock_all_skills(doc, rank=3)
            if self.var_unlock_souls.get():
                unlock_all_souls(doc, min_count=1)
            if self.var_unlock_keys.get():
                unlock_all_keys(doc)

            bak = doc.save(backup_dir=BACKUP_DIR)
            self.load_sav_file()
            self.set_msg(f"存档保存成功！备份已存至 {os.path.basename(bak)}")
            messagebox.showinfo("保存成功", f"已写入 {os.path.basename(doc.path)}\n自动备份：\n{bak}")
        except Exception as e:
            messagebox.showerror("保存存档失败", str(e))

    # ---------------- ACTIONS: SNAPSHOTS ----------------
    def refresh_snapshots_list(self):
        for item in self.tree_snap.get_children():
            self.tree_snap.delete(item)
        for snap in list_snapshots(SNAPSHOT_DIR):
            self.tree_snap.insert(
                "",
                tk.END,
                iid=snap["path"],
                values=(snap["name"], snap["mtime"], ", ".join(snap["files"])),
            )

    def on_create_snapshot(self):
        try:
            dest = create_snapshot(self.save_dir, SNAPSHOT_DIR, self.var_snap_note.get())
            self.var_snap_note.set("")
            self.refresh_snapshots_list()
            self.set_msg(f"已创建快照: {os.path.basename(dest)}")
        except Exception as e:
            messagebox.showerror("创建快照失败", str(e))

    def on_restore_snapshot(self):
        sel = self.tree_snap.selection()
        if not sel:
            messagebox.showinfo("提示", "请先在列表中选择一个快照。")
            return
        snap_path = sel[0]
        if not messagebox.askyesno("确认还原", f"确定要用快照还原当前存档吗？\n（建议先退出游戏再还原；当前存档会自动备份到 backups/）\n\n{os.path.basename(snap_path)}"):
            return
        try:
            restore_snapshot(snap_path, self.save_dir, BACKUP_DIR)
            self.load_sav_file()
            self.set_msg(f"已还原快照: {os.path.basename(snap_path)}")
            messagebox.showinfo("还原成功", "快照已还原！若游戏正在运行，请重启游戏以读取新存档。")
        except Exception as e:
            messagebox.showerror("还原失败", str(e))

    def on_delete_snapshot(self):
        sel = self.tree_snap.selection()
        if not sel:
            return
        snap_path = sel[0]
        if messagebox.askyesno("确认删除", f"确定要删除快照 {os.path.basename(snap_path)} 吗？"):
            shutil.rmtree(snap_path, ignore_errors=True)
            self.refresh_snapshots_list()

    def on_open_savedir(self):
        os.makedirs(self.save_dir, exist_ok=True)
        subprocess.Popen(["explorer", self.save_dir])

    def on_open_snapdir(self):
        os.makedirs(SNAPSHOT_DIR, exist_ok=True)
        subprocess.Popen(["explorer", SNAPSHOT_DIR])

    # ---------------- BACKGROUND LOOP ----------------
    def _tick_loop(self):
        # 1. Global hotkeys
        if self.var_hotkeys.get():
            if self.hotkeys.poll_pressed(VK_F1):
                self.var_lock_alc0.set(not self.var_lock_alc0.get())
                self.set_msg(f"[热键 F1] 锁定玩家醉酒度为0: {'开启' if self.var_lock_alc0.get() else '关闭'}")
            if self.hotkeys.poll_pressed(VK_F2) and self.mem.attached:
                try:
                    mg = self.mem.read_maingame_state()
                    if mg and mg.get("bartender"):
                        f = mg["bartender"]
                        self.mem.set_drinker_alcohol(f["_status_ptr"], f["AlcoholMax"] + 1)
                        self.set_msg("[热键 F2] 已触发一击醉倒对手")
                except Exception:
                    pass
            if self.hotkeys.poll_pressed(VK_F3):
                self.var_lock_lp.set(not self.var_lock_lp.get())
                self.set_msg(f"[热键 F3] 锁定 LP 不减: {'开启' if self.var_lock_lp.get() else '关闭'}")
            if self.hotkeys.poll_pressed(VK_F4):
                self.var_lock_search.set(not self.var_lock_search.get())
                self.set_msg(f"[热键 F4] 锁定探索次数: {'开启' if self.var_lock_search.get() else '关闭'}")
            if self.hotkeys.poll_pressed(VK_F5):
                self.var_lock_free_trick.set(not self.var_lock_free_trick.get())
                self.on_toggle_free_trick()
            if self.hotkeys.poll_pressed(VK_F6):
                self.var_lock_alcmax0.set(not self.var_lock_alcmax0.get())
                self.set_msg(f"[热键 F6] 锁定本局酒量上限为0(自我亵渎): {'开启' if self.var_lock_alcmax0.get() else '关闭'}")

        # 2. Freeze active cheats
        if self.mem.attached:
            try:
                if (
                    self.var_lock_alc0.get()
                    or self.var_lock_alcmax0.get()
                    or self.var_lock_tp.get()
                    or self.var_lock_free_trick.get()
                ):
                    mg = self.mem.read_maingame_state()
                    if mg and mg.get("player"):
                        p = mg["player"]
                        target_alc = 0 if self.var_lock_alc0.get() else p["AlcoholCurrent"]
                        if self.var_lock_alcmax0.get() and not p["bBusted"]:
                            if p["AlcoholMax"] != 0 or p["AlcoholCurrent"] != target_alc:
                                self.mem.set_drinker_alcohol(p["_status_ptr"], target_alc, new_max=0)
                        elif self.var_lock_alc0.get() and p["AlcoholCurrent"] != 0:
                            self.mem.set_drinker_alcohol(p["_status_ptr"], 0)
                        if self.var_lock_tp.get() and p["TotalTP"] < 999:
                            self.mem.set_drinker_tp(p["_status_ptr"], 999)
                    if mg and self.var_lock_free_trick.get() and mg["CoinUsedMultiplier"] != 0.0:
                        self.mem.set_maingame_multipliers(used=0.0)

                if self.var_lock_lp.get():
                    prog = self.mem.read_progress_state()
                    if prog and prog["CurrentLP"] < max(1, prog["CurrentMaxLP"]):
                        self.mem.write_progress_field("CurrentLP", max(1, prog["CurrentMaxLP"]), sync_savedata=True)

                if self.var_lock_search.get():
                    sm = self.mem.read_search_state()
                    if sm and sm["CurrentCanSearchCount"] < max(1, sm["MaxSearchCount"]):
                        self.mem.write_search_count(max(1, sm["MaxSearchCount"]))
            except Exception:
                pass

            # Periodic glass auto-refresh
            delay_ms = 50 if self.var_lock_alcmax0.get() else 200
            glass_mod = 16 if delay_ms == 50 else 4
            if self.var_auto_glass.get() and self.nb.index(self.nb.select()) == 1:
                now_tick = getattr(self, "_tick_cnt", 0)
                if now_tick % glass_mod == 0:
                    self.refresh_glasses()
            self._tick_cnt = getattr(self, "_tick_cnt", 0) + 1
        else:
            delay_ms = 200

        self.root.after(delay_ms, self._tick_loop)


def main():
    try:
        root = tk.Tk()
        PukeyTrainerApp(root)
        root.mainloop()
    except Exception as exc:
        _report_fatal_error("初始化窗口", exc)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
