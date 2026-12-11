from __future__ import annotations

import ctypes
from ctypes import wintypes
import re
import struct
import time

from game_data import GAME_EXE_NAME

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)

TH32CS_SNAPPROCESS = 0x00000002
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_OPERATION = 0x0008
PROCESS_QUERY_INFORMATION = 0x0400
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("th32ModuleID", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("GlblcntUsage", wintypes.DWORD),
        ("ProccntUsage", wintypes.DWORD),
        ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
        ("modBaseSize", wintypes.DWORD),
        ("hModule", wintypes.HMODULE),
        ("szModule", wintypes.WCHAR * 256),
        ("szExePath", wintypes.WCHAR * 260),
    ]


kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32FirstW.restype = wintypes.BOOL
kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32NextW.restype = wintypes.BOOL
kernel32.Module32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MODULEENTRY32W)]
kernel32.Module32FirstW.restype = wintypes.BOOL
kernel32.Module32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MODULEENTRY32W)]
kernel32.Module32NextW.restype = wintypes.BOOL
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.ReadProcessMemory.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_size_t),
]
kernel32.ReadProcessMemory.restype = wintypes.BOOL
kernel32.WriteProcessMemory.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_size_t),
]
kernel32.WriteProcessMemory.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short


# Verified offsets in PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (UE 5.8.4)
RVA_FNAMEPOOL_FALLBACK = 0x08848980
RVA_GUOBJECTARRAY_FALLBACK = 0x08916980
RVA_GWORLD_FALLBACK = 0x089994B0

# UObject / UStruct offsets (UE 5.8.4 Win64)
OFF_UOBJ_FLAGS = 0x08
OFF_UOBJ_INDEX = 0x0C
OFF_UOBJ_CLASS = 0x10
OFF_UOBJ_NAME = 0x18
OFF_UOBJ_OUTER = 0x20
OFF_USTRUCT_SUPER = 0x40
RF_CLASS_DEFAULT_OBJECT = 0x10

# UBCS_PlayerProgressSubsystem
PP_OFFSETS = {
    "CurrentGameLevel": 0x19C,
    "BaseHandLimit": 0x234,
    "CurrentCoins": 0x238,
    "CurrentAlcoholMax": 0x23C,
    "PersistentAlcoholMaxBonus": 0x240,
    "CurrentLP": 0x244,
    "CurrentMaxLP": 0x248,
    "CurrentPlayerLevel": 0x24C,
    "CurrentTotalXP": 0x250,
    "CurrentRunAlcoholConsumed": 0x258,
    "CurrentSoulCapacity": 0x264,
    "CurrentSoulVariety": 0x268,
    "CurrentRound": 0x26C,
    "ClearedRound": 0x270,
    "CurrentLevelWinCount": 0x274,
    "InitialActiveTrickCount": 0x278,
    "InitialActiveTrickCountBonus": 0x27C,
    "SaveData": 0x3D8,
    "NormalSaveData": 0x3E0,
    "ChallengeSaveData": 0x3E8,
}

# UBCS_SaveGame (in-memory)
SG_OFFSETS = {
    "SaveDataVersion": 0x28,
    "ClearRoundIndex": 0x2C,
    "GameLevel": 0x30,
    "LevelWinCount": 0x34,
    "ChallengeMaxStartedInternalLevel": 0x38,
    "ChallengeBattleRound": 0x3C,
    "AlcoholMax": 0x1BC,
    "PersistentAlcoholMaxBonus": 0x1C0,
    "Coins": 0x1C4,
    "LP": 0x1C8,
    "InitialActiveTrickCount": 0x1CC,
    "PlayerLevel": 0x1D0,
    "TotalXP": 0x1D4,
}

# UBCS_MainGameSubsystem
MG_OFFSETS = {
    "Player": 0xB0,
    "Bartender": 0xB8,
    "CurrentPhase": 0xC0,
    "GlassPlacementHandler": 0x1E8,
    "Board": 0x2A8,
    "CurrentTurn": 0x37C,
    "CoinGainedMultiplier": 0x398,
    "CoinUsedMultiplier": 0x39C,
    "FamRuleGauge": 0x630,
}

# ABCS_Drinker
DRINKER_OFFSETS = {
    "AbilitySystem": 0x338,
    "DrinkerStatus": 0x340,
    "DrinkerSkill": 0x348,
}

# UBCS_DrinkerStatusComponent
DS_OFFSETS = {
    "bBusted": 0x120,
    "AlcoholCurrent": 0x124,
    "AlcoholPrevious": 0x128,
    "AlcoholMax": 0x12C,
    "AlcoholCurrentPercent": 0x130,
    "Level": 0x188,
    "LevelUpThreshold": 0x18C,
    "TotalTP": 0x198,
    "TotalAlcoholConsumed": 0x19C,
}

# UBCS_SearchModeSubsystem
SM_OFFSETS = {
    "SearchModePlayer": 0x60,
    "MainGamePlayer": 0x68,
    "MaxSearchCount": 0x74,
    "CurrentCanSearchCount": 0x78,
}

# ABCS_Glass
GLASS_OFFSETS = {
    "DrinkData": 0x2E0,
    "EffectToDrink": 0x2E8,
    "bIsFocusing": 0x2EC,
    "bIsOpenedToPlayer": 0x2ED,
    "bIsKnownToPlayer": 0x2EE,
    "bIsKnownToBartender": 0x2EF,
    "SelectedBy": 0x2F0,
    "PlacedBy": 0x2F8,
}

# UBCS_DrinkDataAsset / ABCS_Drink
DRINK_DA_OFFSETS = {
    "DrinkID": 0x34,
    "Alcohol": 0x4C,
    "FinalAlcohol": 0x50,
    "ResultAlcohol": 0x58,
    "TP": 0x5C,
}

DRINK_ACTOR_OFFSETS = {
    "ID": 0xA8,
    "DefaultAlcohol": 0xB0,
    "DrinkData": 0x2B0,
}


def is_valid_ptr(addr: int) -> bool:
    return 0x10000 < addr < 0x7FFFFFFFFFFF


def find_game_process():
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == INVALID_HANDLE_VALUE:
        return None
    try:
        pe = PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        if not kernel32.Process32FirstW(snap, ctypes.byref(pe)):
            return None
        target_lower = GAME_EXE_NAME.lower()
        while True:
            if pe.szExeFile.lower() == target_lower:
                return pe.th32ProcessID
            if not kernel32.Process32NextW(snap, ctypes.byref(pe)):
                break
        return None
    finally:
        kernel32.CloseHandle(snap)


def get_module_info(pid: int, mod_name: str):
    snap = kernel32.CreateToolhelp32Snapshot(
        TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid
    )
    if snap == INVALID_HANDLE_VALUE:
        return None
    try:
        me = MODULEENTRY32W()
        me.dwSize = ctypes.sizeof(MODULEENTRY32W)
        if not kernel32.Module32FirstW(snap, ctypes.byref(me)):
            return None
        target = mod_name.lower()
        while True:
            if me.szModule.lower() == target:
                base = ctypes.addressof(me.modBaseAddr.contents)
                return base, int(me.modBaseSize)
            if not kernel32.Module32NextW(snap, ctypes.byref(me)):
                break
        return None
    finally:
        kernel32.CloseHandle(snap)


class UEMemoryClient:
    def __init__(self):
        self.pid = 0
        self.handle = None
        self.base_addr = 0
        self.module_size = 0
        self.fname_pool = 0
        self.guobject_array = 0
        self.gworld_ptr = 0

        self._fname_cache = {}
        self._class_chain_cache = {}  # class_ptr -> list of class names
        self._cached_objs = {}  # key -> ptr

    @property
    def attached(self) -> bool:
        return bool(self.handle and self.pid and self.base_addr)

    def detach(self):
        if self.handle:
            kernel32.CloseHandle(self.handle)
        self.handle = None
        self.pid = 0
        self.base_addr = 0
        self.module_size = 0
        self.fname_pool = 0
        self.guobject_array = 0
        self.gworld_ptr = 0
        self._fname_cache.clear()
        self._class_chain_cache.clear()
        self._cached_objs.clear()

    def attach(self) -> str:
        self.detach()
        pid = find_game_process()
        if not pid:
            raise RuntimeError(f"未检测到游戏进程 {GAME_EXE_NAME}，请先启动游戏。")
        h = kernel32.OpenProcess(
            PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION | PROCESS_QUERY_INFORMATION,
            False,
            pid,
        )
        if not h:
            err = ctypes.get_last_error()
            raise RuntimeError(f"OpenProcess 失败 (PID={pid}, err={err})，请尝试以管理员身份运行。")
        mod = get_module_info(pid, GAME_EXE_NAME)
        if not mod:
            kernel32.CloseHandle(h)
            raise RuntimeError(f"未找到模块 {GAME_EXE_NAME}")

        self.pid = pid
        self.handle = h
        self.base_addr, self.module_size = mod

        try:
            self._resolve_globals()
        except Exception:
            self.detach()
            raise
        return f"已附加 PID={self.pid} Base=0x{self.base_addr:X}"

    def read_bytes(self, addr: int, size: int) -> bytes:
        if not self.handle or not is_valid_ptr(addr) or size <= 0:
            raise ValueError(f"无效读取地址 0x{addr:X}")
        buf = (ctypes.c_ubyte * size)()
        read_sz = ctypes.c_size_t(0)
        ok = kernel32.ReadProcessMemory(
            self.handle,
            ctypes.c_void_p(addr),
            buf,
            size,
            ctypes.byref(read_sz),
        )
        if not ok or read_sz.value == 0:
            raise OSError(f"ReadProcessMemory failed at 0x{addr:X} (err={ctypes.get_last_error()})")
        return bytes(buf[: read_sz.value])

    def read_bytes_safe(self, addr: int, size: int) -> bytes | None:
        try:
            b = self.read_bytes(addr, size)
            return b if len(b) == size else None
        except Exception:
            return None

    def read_u8(self, addr: int) -> int:
        return self.read_bytes(addr, 1)[0]

    def read_u16(self, addr: int) -> int:
        return struct.unpack("<H", self.read_bytes(addr, 2))[0]

    def read_i32(self, addr: int) -> int:
        return struct.unpack("<i", self.read_bytes(addr, 4))[0]

    def read_u32(self, addr: int) -> int:
        return struct.unpack("<I", self.read_bytes(addr, 4))[0]

    def read_f32(self, addr: int) -> float:
        return struct.unpack("<f", self.read_bytes(addr, 4))[0]

    def read_u64(self, addr: int) -> int:
        return struct.unpack("<Q", self.read_bytes(addr, 8))[0]

    def write_bytes(self, addr: int, data: bytes):
        if not self.handle or not is_valid_ptr(addr):
            raise ValueError(f"无效写入地址 0x{addr:X}")
        buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        written = ctypes.c_size_t(0)
        ok = kernel32.WriteProcessMemory(
            self.handle,
            ctypes.c_void_p(addr),
            buf,
            len(data),
            ctypes.byref(written),
        )
        if not ok or written.value != len(data):
            raise OSError(f"WriteProcessMemory failed at 0x{addr:X} (err={ctypes.get_last_error()})")

    def write_u8(self, addr: int, val: int):
        self.write_bytes(addr, bytes([val & 0xFF]))

    def write_i32(self, addr: int, val: int):
        self.write_bytes(addr, struct.pack("<i", int(val)))

    def write_f32(self, addr: int, val: float):
        self.write_bytes(addr, struct.pack("<f", float(val)))

    def _read_pe_text_bounds(self):
        hdr = self.read_bytes(self.base_addr, 0x1000)
        pe_off, = struct.unpack_from("<I", hdr, 0x3C)
        num_sec, = struct.unpack_from("<H", hdr, pe_off + 6)
        opt_sz, = struct.unpack_from("<H", hdr, pe_off + 20)
        sec_off = pe_off + 24 + opt_sz
        for i in range(num_sec):
            o = sec_off + i * 40
            name = hdr[o : o + 8].split(b"\x00")[0].decode("ascii", "ignore")
            if name == ".text":
                vsize, vaddr = struct.unpack_from("<II", hdr, o + 8)
                return self.base_addr + vaddr, vsize
        return self.base_addr + 0x1000, min(self.module_size, 0x6900000)

    def _scan_text_aob(self, text_start: int, text_size: int, pattern: str) -> int | None:
        tokens = pattern.split()
        regex = b"".join(
            b"." if t in ("?", "??") else re.escape(bytes([int(t, 16)]))
            for t in tokens
        )
        pat = re.compile(regex, re.DOTALL)
        chunk_sz = 4 * 1024 * 1024
        overlap = 64
        off = 0
        while off < text_size:
            to_read = min(chunk_sz, text_size - off)
            buf = self.read_bytes_safe(text_start + off, to_read)
            if buf:
                m = pat.search(buf)
                if m:
                    return text_start + off + m.start()
            if off + to_read >= text_size:
                break
            off += to_read - overlap
        return None

    def _resolve_rip(self, instr_addr: int, disp_offset: int = 3) -> int:
        disp = self.read_i32(instr_addr + disp_offset)
        return instr_addr + disp_offset + 4 + disp

    def _resolve_globals(self):
        text_start, text_size = self._read_pe_text_bounds()

        hit_fn = self._scan_text_aob(
            text_start,
            text_size,
            "4C 8D 05 ? ? ? ? EB 16 48 8D 0D ? ? ? ? E8",
        )
        if hit_fn:
            self.fname_pool = self._resolve_rip(hit_fn, 3)
        else:
            self.fname_pool = self.base_addr + RVA_FNAMEPOOL_FALLBACK

        hit_obj = self._scan_text_aob(
            text_start,
            text_size,
            "48 8B 05 ? ? ? ? 48 8B 0C C8 48 8D 04 D1 EB",
        )
        if hit_obj:
            self.guobject_array = self._resolve_rip(hit_obj, 3)
        else:
            self.guobject_array = self.base_addr + RVA_GUOBJECTARRAY_FALLBACK

        hit_world = self._scan_text_aob(
            text_start,
            text_size,
            "48 8B 1D ? ? ? ? 48 85 DB 74 ? 41 B0 01",
        )
        if hit_world:
            self.gworld_ptr = self._resolve_rip(hit_world, 3)
        else:
            self.gworld_ptr = self.base_addr + RVA_GWORLD_FALLBACK

        # Sanity check FName(0) == "None"
        if self.get_fname(0) != "None":
            # Try fallback if AOB matched something unexpected
            self.fname_pool = self.base_addr + RVA_FNAMEPOOL_FALLBACK
            self._fname_cache.clear()
            if self.get_fname(0) != "None":
                raise RuntimeError("FNamePool 校验失败（FName(0) != 'None'），游戏版本可能不匹配。")

    def get_fname(self, comp_index: int) -> str:
        if comp_index in self._fname_cache:
            return self._fname_cache[comp_index]
        block_idx = comp_index >> 16
        offset = comp_index & 0xFFFF
        if block_idx >= 8192:
            return ""
        blk_ptr_bytes = self.read_bytes_safe(self.fname_pool + 0x10 + block_idx * 8, 8)
        if not blk_ptr_bytes:
            return ""
        blk_ptr = struct.unpack("<Q", blk_ptr_bytes)[0]
        if not is_valid_ptr(blk_ptr):
            return ""
        entry_addr = blk_ptr + offset * 2
        hdr_bytes = self.read_bytes_safe(entry_addr, 2)
        if not hdr_bytes:
            return ""
        header = struct.unpack("<H", hdr_bytes)[0]
        is_wide = bool(header & 1)
        length = header >> 6
        if length <= 0 or length > 512:
            return ""
        byte_len = length * 2 if is_wide else length
        raw = self.read_bytes_safe(entry_addr + 2, byte_len)
        if not raw:
            return ""
        name = (
            raw.decode("utf-16le", errors="replace")
            if is_wide
            else raw.decode("utf-8", errors="replace")
        )
        self._fname_cache[comp_index] = name
        return name

    def get_object_name(self, obj_ptr: int) -> str:
        b = self.read_bytes_safe(obj_ptr + OFF_UOBJ_NAME, 8)
        if not b:
            return ""
        comp_idx, num = struct.unpack("<Ii", b)
        base = self.get_fname(comp_idx)
        if num > 0:
            return f"{base}_{num - 1}"
        return base

    def get_class_chain(self, cls_ptr: int) -> list[str]:
        if cls_ptr in self._class_chain_cache:
            return self._class_chain_cache[cls_ptr]
        chain = []
        cur = cls_ptr
        for _ in range(12):
            if not is_valid_ptr(cur):
                break
            nm = self.get_object_name(cur)
            if nm:
                chain.append(nm)
            nxt = self.read_bytes_safe(cur + OFF_USTRUCT_SUPER, 8)
            if not nxt:
                break
            cur = struct.unpack("<Q", nxt)[0]
        self._class_chain_cache[cls_ptr] = chain
        return chain

    def is_object_a(self, obj_ptr: int, target_class_name: str) -> bool:
        if not is_valid_ptr(obj_ptr):
            return False
        hdr = self.read_bytes_safe(obj_ptr + OFF_UOBJ_FLAGS, 16)
        if not hdr:
            return False
        flags, _, cls_ptr = struct.unpack("<IIQ", hdr)
        if flags & RF_CLASS_DEFAULT_OBJECT:
            return False
        return target_class_name in self.get_class_chain(cls_ptr)

    def scan_objects_by_classes(self, target_classes: set[str]) -> dict[str, list[int]]:
        results = {c: [] for c in target_classes}
        arr_hdr = self.read_bytes_safe(self.guobject_array, 12)
        if not arr_hdr:
            return results
        objects_ptr, num_elements = struct.unpack("<Q I", arr_hdr)
        if not is_valid_ptr(objects_ptr) or num_elements <= 0 or num_elements > 2_000_000:
            return results

        chunk_size = 0x10000
        item_size = 24
        num_chunks = (num_elements + chunk_size - 1) // chunk_size
        chunk_ptrs_raw = self.read_bytes_safe(objects_ptr, num_chunks * 8)
        if not chunk_ptrs_raw:
            return results
        chunk_ptrs = struct.unpack(f"<{num_chunks}Q", chunk_ptrs_raw)

        # Quick class pointer cache for target match
        cls_match_cache = {}
        for c_idx, c_ptr in enumerate(chunk_ptrs):
            if not is_valid_ptr(c_ptr):
                continue
            count = min(chunk_size, num_elements - c_idx * chunk_size)
            chunk_buf = self.read_bytes_safe(c_ptr, count * item_size)
            if not chunk_buf:
                continue
            for i in range(count):
                obj_ptr = struct.unpack_from("<Q", chunk_buf, i * item_size + 8)[0]
                if not is_valid_ptr(obj_ptr):
                    continue
                hdr = self.read_bytes_safe(obj_ptr + OFF_UOBJ_FLAGS, 16)
                if not hdr:
                    continue
                flags, _, cls_ptr = struct.unpack("<IIQ", hdr)
                if flags & RF_CLASS_DEFAULT_OBJECT:
                    continue
                if not is_valid_ptr(cls_ptr):
                    continue
                matched = cls_match_cache.get(cls_ptr)
                if matched is None:
                    chain = self.get_class_chain(cls_ptr)
                    matched = [tc for tc in target_classes if tc in chain]
                    cls_match_cache[cls_ptr] = matched
                if matched:
                    obj_name = self.get_object_name(obj_ptr)
                    if obj_name.startswith("Default__"):
                        continue
                    for tc in matched:
                        results[tc].append(obj_ptr)
        return results

    def _get_cached_singleton(self, class_name: str) -> int:
        ptr = self._cached_objs.get(class_name, 0)
        if ptr and self.is_object_a(ptr, class_name):
            return ptr
        found = self.scan_objects_by_classes({class_name}).get(class_name, [])
        # Prefer the last active instance if multiple exist
        ptr = found[-1] if found else 0
        if ptr:
            self._cached_objs[class_name] = ptr
        else:
            self._cached_objs.pop(class_name, None)
        return ptr

    def refresh_subsystems(self):
        found = self.scan_objects_by_classes(
            {
                "BCS_PlayerProgressSubsystem",
                "BCS_MainGameSubsystem",
                "BCS_SearchModeSubsystem",
            }
        )
        for k, lst in found.items():
            if lst:
                self._cached_objs[k] = lst[-1]
            else:
                self._cached_objs.pop(k, None)

    def read_progress_state(self) -> dict | None:
        pp = self._get_cached_singleton("BCS_PlayerProgressSubsystem")
        if not pp:
            return None
        state = {"_ptr": pp}
        for k, off in PP_OFFSETS.items():
            if k in ("SaveData", "NormalSaveData", "ChallengeSaveData"):
                state[k] = self.read_u64(pp + off)
            else:
                state[k] = self.read_i32(pp + off)
        sd = state.get("SaveData", 0)
        if is_valid_ptr(sd):
            state["_save_mem"] = {
                "ClearRoundIndex": self.read_i32(sd + SG_OFFSETS["ClearRoundIndex"]),
                "GameLevel": self.read_i32(sd + SG_OFFSETS["GameLevel"]),
                "LevelWinCount": self.read_i32(sd + SG_OFFSETS["LevelWinCount"]),
                "ChallengeMaxStartedInternalLevel": self.read_i32(
                    sd + SG_OFFSETS["ChallengeMaxStartedInternalLevel"]
                ),
                "ChallengeBattleRound": self.read_i32(
                    sd + SG_OFFSETS["ChallengeBattleRound"]
                ),
                "Coins": self.read_i32(sd + SG_OFFSETS["Coins"]),
                "LP": self.read_i32(sd + SG_OFFSETS["LP"]),
                "AlcoholMax": self.read_i32(sd + SG_OFFSETS["AlcoholMax"]),
                "PlayerLevel": self.read_i32(sd + SG_OFFSETS["PlayerLevel"]),
                "TotalXP": self.read_i32(sd + SG_OFFSETS["TotalXP"]),
            }
        return state

    def write_progress_field(self, field: str, value: int, sync_savedata: bool = True):
        pp = self._get_cached_singleton("BCS_PlayerProgressSubsystem")
        if not pp:
            raise RuntimeError("未找到 BCS_PlayerProgressSubsystem 实例")
        if field not in PP_OFFSETS:
            raise ValueError(f"未知字段: {field}")
        self.write_i32(pp + PP_OFFSETS[field], int(value))
        if sync_savedata:
            sd = self.read_u64(pp + PP_OFFSETS["SaveData"])
            if is_valid_ptr(sd):
                mapping = {
                    "CurrentCoins": "Coins",
                    "CurrentLP": "LP",
                    "CurrentAlcoholMax": "AlcoholMax",
                    "PersistentAlcoholMaxBonus": "PersistentAlcoholMaxBonus",
                    "CurrentPlayerLevel": "PlayerLevel",
                    "CurrentTotalXP": "TotalXP",
                    "ClearedRound": "ClearRoundIndex",
                    "CurrentGameLevel": "GameLevel",
                    "CurrentLevelWinCount": "LevelWinCount",
                    "InitialActiveTrickCount": "InitialActiveTrickCount",
                }
                sg_key = mapping.get(field)
                if sg_key:
                    self.write_i32(sd + SG_OFFSETS[sg_key], int(value))

    def write_save_mem_field(self, sg_field: str, value: int):
        pp = self._get_cached_singleton("BCS_PlayerProgressSubsystem")
        if not pp:
            raise RuntimeError("未找到 BCS_PlayerProgressSubsystem 实例")
        sd = self.read_u64(pp + PP_OFFSETS["SaveData"])
        if not is_valid_ptr(sd):
            raise RuntimeError("内存中 SaveData 指针无效")
        self.write_i32(sd + SG_OFFSETS[sg_field], int(value))

    def read_search_state(self) -> dict | None:
        sm = self._get_cached_singleton("BCS_SearchModeSubsystem")
        if not sm:
            return None
        return {
            "_ptr": sm,
            "MaxSearchCount": self.read_i32(sm + SM_OFFSETS["MaxSearchCount"]),
            "CurrentCanSearchCount": self.read_i32(sm + SM_OFFSETS["CurrentCanSearchCount"]),
        }

    def write_search_count(self, new_val: int, max_val: int | None = None):
        sm = self._get_cached_singleton("BCS_SearchModeSubsystem")
        if not sm:
            raise RuntimeError("未找到 BCS_SearchModeSubsystem 实例")
        self.write_i32(sm + SM_OFFSETS["CurrentCanSearchCount"], int(new_val))
        if max_val is not None:
            self.write_i32(sm + SM_OFFSETS["MaxSearchCount"], int(max_val))

    def _read_drinker_status(self, drinker_ptr: int) -> dict | None:
        if not is_valid_ptr(drinker_ptr):
            return None
        ds_ptr = self.read_u64(drinker_ptr + DRINKER_OFFSETS["DrinkerStatus"])
        if not is_valid_ptr(ds_ptr):
            return None
        return {
            "_drinker_ptr": drinker_ptr,
            "_status_ptr": ds_ptr,
            "bBusted": self.read_u8(ds_ptr + DS_OFFSETS["bBusted"]),
            "AlcoholCurrent": self.read_i32(ds_ptr + DS_OFFSETS["AlcoholCurrent"]),
            "AlcoholPrevious": self.read_i32(ds_ptr + DS_OFFSETS["AlcoholPrevious"]),
            "AlcoholMax": self.read_i32(ds_ptr + DS_OFFSETS["AlcoholMax"]),
            "AlcoholCurrentPercent": self.read_f32(ds_ptr + DS_OFFSETS["AlcoholCurrentPercent"]),
            "Level": self.read_i32(ds_ptr + DS_OFFSETS["Level"]),
            "TotalTP": self.read_i32(ds_ptr + DS_OFFSETS["TotalTP"]),
        }

    def read_maingame_state(self) -> dict | None:
        mg = self._get_cached_singleton("BCS_MainGameSubsystem")
        if not mg:
            return None
        player_ptr = self.read_u64(mg + MG_OFFSETS["Player"])
        bartender_ptr = self.read_u64(mg + MG_OFFSETS["Bartender"])
        return {
            "_ptr": mg,
            "CurrentPhase": self.read_i32(mg + MG_OFFSETS["CurrentPhase"]),
            "CurrentTurn": self.read_i32(mg + MG_OFFSETS["CurrentTurn"]),
            "CoinGainedMultiplier": self.read_f32(mg + MG_OFFSETS["CoinGainedMultiplier"]),
            "CoinUsedMultiplier": self.read_f32(mg + MG_OFFSETS["CoinUsedMultiplier"]),
            "FamRuleGauge": self.read_i32(mg + MG_OFFSETS["FamRuleGauge"]),
            "player": self._read_drinker_status(player_ptr),
            "bartender": self._read_drinker_status(bartender_ptr),
        }

    def set_drinker_alcohol(self, status_ptr: int, new_val: int, new_max: int | None = None):
        if not is_valid_ptr(status_ptr):
            raise RuntimeError("DrinkerStatus 指针无效")
        if new_max is not None:
            amax = max(0, int(new_max))
            self.write_i32(status_ptr + DS_OFFSETS["AlcoholMax"], amax)
        else:
            amax = max(0, self.read_i32(status_ptr + DS_OFFSETS["AlcoholMax"]))
        val = max(0, int(new_val))
        self.write_i32(status_ptr + DS_OFFSETS["AlcoholCurrent"], val)
        pct = float(val) / float(amax) if amax > 0 else 0.0
        self.write_f32(status_ptr + DS_OFFSETS["AlcoholCurrentPercent"], pct)

    def set_drinker_tp(self, status_ptr: int, tp_val: int):
        if not is_valid_ptr(status_ptr):
            raise RuntimeError("DrinkerStatus 指针无效")
        self.write_i32(status_ptr + DS_OFFSETS["TotalTP"], int(tp_val))

    def set_maingame_multipliers(self, gained: float | None = None, used: float | None = None):
        mg = self._get_cached_singleton("BCS_MainGameSubsystem")
        if not mg:
            raise RuntimeError("未找到 BCS_MainGameSubsystem 实例")
        if gained is not None:
            self.write_f32(mg + MG_OFFSETS["CoinGainedMultiplier"], float(gained))
        if used is not None:
            self.write_f32(mg + MG_OFFSETS["CoinUsedMultiplier"], float(used))

    def scan_glasses(self) -> list[dict]:
        mg = self._get_cached_singleton("BCS_MainGameSubsystem")
        player_ptr = self.read_u64(mg + MG_OFFSETS["Player"]) if mg else 0
        bartender_ptr = self.read_u64(mg + MG_OFFSETS["Bartender"]) if mg else 0

        found = self.scan_objects_by_classes({"BCS_Glass"}).get("BCS_Glass", [])
        glasses = []
        for g_ptr in found:
            drink_ptr = self.read_u64(g_ptr + GLASS_OFFSETS["DrinkData"])
            placed_by = self.read_u64(g_ptr + GLASS_OFFSETS["PlacedBy"])
            if not is_valid_ptr(drink_ptr):
                continue

            # Resolve drink info whether DrinkData is UBCS_DrinkDataAsset or ABCS_Drink
            d_hdr = self.read_bytes_safe(drink_ptr + OFF_UOBJ_FLAGS, 16)
            if not d_hdr:
                continue
            _, _, d_cls = struct.unpack("<IIQ", d_hdr)
            d_chain = self.get_class_chain(d_cls)
            d_name = self.get_object_name(drink_ptr)

            drink_id = 0
            alcohol = 0
            final_alcohol = 0
            result_alcohol = 0
            tp = 0
            data_asset_ptr = 0

            if "BCS_DrinkDataAsset" in d_chain:
                data_asset_ptr = drink_ptr
            elif "BCS_Drink" in d_chain:
                sub_da = self.read_u64(drink_ptr + DRINK_ACTOR_OFFSETS["DrinkData"])
                if is_valid_ptr(sub_da):
                    data_asset_ptr = sub_da
                    d_name = self.get_object_name(sub_da)
                else:
                    drink_id = self.read_i32(drink_ptr + DRINK_ACTOR_OFFSETS["ID"])
                    alcohol = self.read_i32(drink_ptr + DRINK_ACTOR_OFFSETS["DefaultAlcohol"])
                    final_alcohol = alcohol

            if is_valid_ptr(data_asset_ptr):
                drink_id = self.read_i32(data_asset_ptr + DRINK_DA_OFFSETS["DrinkID"])
                alcohol = self.read_i32(data_asset_ptr + DRINK_DA_OFFSETS["Alcohol"])
                final_alcohol = self.read_i32(data_asset_ptr + DRINK_DA_OFFSETS["FinalAlcohol"])
                result_alcohol = self.read_i32(data_asset_ptr + DRINK_DA_OFFSETS["ResultAlcohol"])
                tp = self.read_i32(data_asset_ptr + DRINK_DA_OFFSETS["TP"])

            if placed_by == player_ptr and is_valid_ptr(player_ptr):
                placer_label = "玩家"
            elif placed_by == bartender_ptr and is_valid_ptr(bartender_ptr):
                placer_label = "酒娘(Fam)"
            elif is_valid_ptr(placed_by):
                placer_label = self.get_object_name(placed_by)
            else:
                placer_label = "系统/桌面"

            glasses.append(
                {
                    "_ptr": g_ptr,
                    "_drink_da_ptr": data_asset_ptr,
                    "obj_name": self.get_object_name(g_ptr),
                    "drink_asset": d_name,
                    "drink_id": drink_id,
                    "alcohol": alcohol,
                    "final_alcohol": final_alcohol,
                    "result_alcohol": result_alcohol,
                    "tp": tp,
                    "placer": placer_label,
                    "opened_to_player": bool(self.read_u8(g_ptr + GLASS_OFFSETS["bIsOpenedToPlayer"])),
                    "known_to_player": bool(self.read_u8(g_ptr + GLASS_OFFSETS["bIsKnownToPlayer"])),
                    "focusing": bool(self.read_u8(g_ptr + GLASS_OFFSETS["bIsFocusing"])),
                }
            )
        return glasses

    def reveal_all_glasses(self) -> int:
        glasses = self.scan_glasses()
        for g in glasses:
            self.write_u8(g["_ptr"] + GLASS_OFFSETS["bIsKnownToPlayer"], 1)
        return len(glasses)


class HotkeyTracker:
    def __init__(self):
        self._was_down = {}

    def poll_pressed(self, vk_code: int) -> bool:
        down = bool(user32.GetAsyncKeyState(vk_code) & 0x8000)
        prev = self._was_down.get(vk_code, False)
        self._was_down[vk_code] = down
        return down and not prev
