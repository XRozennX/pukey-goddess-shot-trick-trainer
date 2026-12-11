from __future__ import annotations

import os
import shutil
import struct
import datetime

from game_data import (
    ALL_DRINK_IDS,
    ALL_KEY_ITEM_IDS,
    ALL_SKILL_ITEM_IDS,
    ALL_SOUL_IDS,
    SAVE_DIR_DEFAULT,
)


def _read_fstr(buf: bytes, pos: int):
    length, = struct.unpack_from("<i", buf, pos)
    pos += 4
    if length == 0:
        return "", pos, False
    if length < 0:
        n = (-length) * 2
        s = buf[pos : pos + n - 2].decode("utf-16le", errors="strict")
        return s, pos + n, True
    s = buf[pos : pos + length - 1].decode("utf-8", errors="strict")
    return s, pos + length, False


def _write_fstr(s: str, wide: bool = False) -> bytes:
    if s == "":
        return struct.pack("<i", 0)
    if not wide:
        try:
            b = s.encode("ascii")
            return struct.pack("<i", len(b) + 1) + b + b"\x00"
        except UnicodeEncodeError:
            wide = True
    if wide:
        b = s.encode("utf-16le")
        return struct.pack("<i", -(len(s) + 1)) + b + b"\x00\x00"
    b = s.encode("utf-8")
    return struct.pack("<i", len(b) + 1) + b + b"\x00"


def _read_type_node(buf: bytes, pos: int):
    name, pos, _ = _read_fstr(buf, pos)
    cnt, = struct.unpack_from("<i", buf, pos)
    pos += 4
    inners = []
    for _ in range(cnt):
        node, pos = _read_type_node(buf, pos)
        inners.append(node)
    return (name, inners), pos


def _write_type_node(node) -> bytes:
    name, inners = node
    out = _write_fstr(name) + struct.pack("<i", len(inners))
    for ch in inners:
        out += _write_type_node(ch)
    return out


def _read_prop_list(buf: bytes, pos: int):
    props = []
    while pos < len(buf):
        pname, pos, _ = _read_fstr(buf, pos)
        if pname == "None":
            break
        ptype, pos = _read_type_node(buf, pos)
        size, = struct.unpack_from("<i", buf, pos)
        pos += 4
        flags = buf[pos]
        pos += 1
        extra = {}
        if flags & 0x01:
            arr_idx, = struct.unpack_from("<i", buf, pos)
            pos += 4
            extra["arr_idx"] = arr_idx
        if flags & 0x02:
            extra["guid"] = buf[pos : pos + 16]
            pos += 16
        if flags & 0x04:
            extra["ext"] = buf[pos : pos + 1]
            pos += 1

        tname, inners = ptype
        start = pos
        if tname == "BoolProperty":
            val = bool(flags & 0x10)
        elif tname == "IntProperty":
            val, = struct.unpack_from("<i", buf, pos)
            pos += 4
        elif tname == "UInt32Property":
            val, = struct.unpack_from("<I", buf, pos)
            pos += 4
        elif tname == "Int64Property":
            val, = struct.unpack_from("<q", buf, pos)
            pos += 8
        elif tname == "FloatProperty":
            val, = struct.unpack_from("<f", buf, pos)
            pos += 4
        elif tname == "DoubleProperty":
            val, = struct.unpack_from("<d", buf, pos)
            pos += 8
        elif tname in ("StrProperty", "NameProperty", "EnumProperty"):
            val, pos, w = _read_fstr(buf, pos)
            if w:
                extra["val_wide"] = True
        elif tname == "ArrayProperty":
            cnt, = struct.unpack_from("<i", buf, pos)
            pos += 4
            et = inners[0][0]
            arr = []
            for _ in range(cnt):
                if et == "IntProperty":
                    v, = struct.unpack_from("<i", buf, pos)
                    pos += 4
                    arr.append(v)
                elif et in ("NameProperty", "StrProperty"):
                    v, pos, _ = _read_fstr(buf, pos)
                    arr.append(v)
                else:
                    pos = start + size
                    arr = ("__RAW__", buf[start : start + size])
                    break
            val = arr
        elif tname == "MapProperty":
            num_rem, = struct.unpack_from("<i", buf, pos)
            pos += 4
            cnt, = struct.unpack_from("<i", buf, pos)
            pos += 4
            kt, vt = inners[0][0], inners[1][0]
            items = []
            for _ in range(cnt):
                if kt == "IntProperty":
                    k, = struct.unpack_from("<i", buf, pos)
                    pos += 4
                elif kt in ("NameProperty", "StrProperty"):
                    k, pos, _ = _read_fstr(buf, pos)
                else:
                    pos = start + size
                    items = ("__RAW__", buf[start : start + size])
                    break
                if vt == "IntProperty":
                    v, = struct.unpack_from("<i", buf, pos)
                    pos += 4
                elif vt in ("NameProperty", "StrProperty"):
                    v, pos, _ = _read_fstr(buf, pos)
                else:
                    pos = start + size
                    items = ("__RAW__", buf[start : start + size])
                    break
                items.append((k, v))
            val = {"num_rem": num_rem, "items": items}
        elif tname == "StructProperty":
            st = inners[0][0]
            if st == "DateTime":
                val, = struct.unpack_from("<q", buf, pos)
                pos += 8
            elif st == "BCS_SearchSaveState":
                val, pos = _read_prop_list(buf, pos)
            else:
                val = ("__RAW__", buf[start : start + size])
                pos = start + size
        else:
            val = ("__RAW__", buf[start : start + size])
            pos = start + size

        if pos - start != size:
            raise ValueError(
                f"Property {pname} size mismatch: expected {size}, parsed {pos - start}"
            )
        props.append(
            {
                "name": pname,
                "type": ptype,
                "flags": flags,
                "extra": extra,
                "val": val,
            }
        )
    return props, pos


def _write_prop_list(props) -> bytes:
    out = bytearray()
    for p in props:
        out += _write_fstr(p["name"])
        out += _write_type_node(p["type"])
        tname, inners = p["type"]
        flags = p["flags"]
        extra = p["extra"]
        val = p["val"]

        if tname == "BoolProperty":
            payload = b""
            if val:
                flags |= 0x10
            else:
                flags &= ~0x10
        elif tname == "IntProperty":
            payload = struct.pack("<i", int(val))
        elif tname == "UInt32Property":
            payload = struct.pack("<I", int(val))
        elif tname == "Int64Property":
            payload = struct.pack("<q", int(val))
        elif tname == "FloatProperty":
            payload = struct.pack("<f", float(val))
        elif tname == "DoubleProperty":
            payload = struct.pack("<d", float(val))
        elif tname in ("StrProperty", "NameProperty", "EnumProperty"):
            payload = _write_fstr(str(val), wide=extra.get("val_wide", False))
        elif tname == "ArrayProperty":
            if isinstance(val, tuple) and val[0] == "__RAW__":
                payload = val[1]
            else:
                et = inners[0][0]
                buf = bytearray(struct.pack("<i", len(val)))
                for v in val:
                    if et == "IntProperty":
                        buf += struct.pack("<i", int(v))
                    elif et in ("NameProperty", "StrProperty"):
                        buf += _write_fstr(str(v))
                payload = bytes(buf)
        elif tname == "MapProperty":
            items = val["items"]
            if isinstance(items, tuple) and items[0] == "__RAW__":
                payload = items[1]
            else:
                kt, vt = inners[0][0], inners[1][0]
                buf = bytearray(struct.pack("<ii", val.get("num_rem", 0), len(items)))
                for k, v in items:
                    if kt == "IntProperty":
                        buf += struct.pack("<i", int(k))
                    elif kt in ("NameProperty", "StrProperty"):
                        buf += _write_fstr(str(k))
                    if vt == "IntProperty":
                        buf += struct.pack("<i", int(v))
                    elif vt in ("NameProperty", "StrProperty"):
                        buf += _write_fstr(str(v))
                payload = bytes(buf)
        elif tname == "StructProperty":
            st = inners[0][0]
            if st == "DateTime":
                payload = struct.pack("<q", int(val))
            elif isinstance(val, list):
                payload = _write_prop_list(val)
            else:
                payload = val[1]
        else:
            payload = val[1]

        out += struct.pack("<iB", len(payload), flags)
        if flags & 0x01:
            out += struct.pack("<i", extra["arr_idx"])
        if flags & 0x02:
            out += extra["guid"]
        if flags & 0x04:
            out += extra["ext"]
        out += payload
    out += _write_fstr("None")
    return bytes(out)


class GVASDocument:
    def __init__(self, path: str):
        self.path = path
        with open(path, "rb") as f:
            b = f.read()
        if b[:4] != b"GVAS":
            raise ValueError(f"不是有效的 UE GVAS 存档文件: {path}")
        pos = 4 + 22
        _, pos, _ = _read_fstr(b, pos)
        _, cv_cnt = struct.unpack_from("<II", b, pos)
        pos += 8 + cv_cnt * 20
        save_cls, pos, _ = _read_fstr(b, pos)
        self.header_bytes = b[:pos]
        self.save_class = save_cls
        if pos < len(b) and b[pos : pos + 1] == b"\x00":
            self.after_class_byte = b"\x00"
            pos += 1
        else:
            self.after_class_byte = b""
        self.properties, pos = _read_prop_list(b, pos)
        self.trailing_bytes = b[pos:]

    def to_bytes(self) -> bytes:
        return (
            self.header_bytes
            + self.after_class_byte
            + _write_prop_list(self.properties)
            + self.trailing_bytes
        )

    def save(self, backup_dir: str = None) -> str:
        backup_path = ""
        if backup_dir and os.path.exists(self.path):
            os.makedirs(backup_dir, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            base = os.path.basename(self.path)
            backup_path = os.path.join(backup_dir, f"{base}.{ts}.bak")
            shutil.copy2(self.path, backup_path)
        data = self.to_bytes()
        tmp_path = self.path + ".tmp"
        with open(tmp_path, "wb") as f:
            f.write(data)
        os.replace(tmp_path, self.path)
        return backup_path

    def get_prop(self, name: str):
        for p in self.properties:
            if p["name"] == name:
                return p
        return None

    def get_val(self, name: str, default=None):
        p = self.get_prop(name)
        return p["val"] if p is not None else default

    def set_or_add_int(self, name: str, value: int):
        p = self.get_prop(name)
        if p is not None:
            p["val"] = int(value)
        else:
            self._insert_prop(
                {
                    "name": name,
                    "type": ("IntProperty", []),
                    "flags": 0,
                    "extra": {},
                    "val": int(value),
                }
            )

    def set_or_add_bool(self, name: str, value: bool):
        p = self.get_prop(name)
        if p is not None:
            p["val"] = bool(value)
        else:
            self._insert_prop(
                {
                    "name": name,
                    "type": ("BoolProperty", []),
                    "flags": 0x10 if value else 0x00,
                    "extra": {},
                    "val": bool(value),
                }
            )

    def set_or_add_int_array(self, name: str, values: list):
        p = self.get_prop(name)
        vals = [int(x) for x in values]
        if p is not None:
            p["val"] = vals
        else:
            self._insert_prop(
                {
                    "name": name,
                    "type": ("ArrayProperty", [("IntProperty", [])]),
                    "flags": 0,
                    "extra": {},
                    "val": vals,
                }
            )

    def set_or_add_name_array(self, name: str, values: list):
        p = self.get_prop(name)
        vals = [str(x) for x in values]
        if p is not None:
            p["val"] = vals
        else:
            self._insert_prop(
                {
                    "name": name,
                    "type": ("ArrayProperty", [("NameProperty", [])]),
                    "flags": 0,
                    "extra": {},
                    "val": vals,
                }
            )

    def set_or_add_int_map(self, name: str, items: list):
        p = self.get_prop(name)
        norm = [(int(k), int(v)) for k, v in items]
        if p is not None:
            p["val"]["items"] = norm
        else:
            self._insert_prop(
                {
                    "name": name,
                    "type": ("MapProperty", [("IntProperty", []), ("IntProperty", [])]),
                    "flags": 0,
                    "extra": {},
                    "val": {"num_rem": 0, "items": norm},
                }
            )

    def set_or_add_name_int_map(self, name: str, items: list):
        p = self.get_prop(name)
        norm = [(str(k), int(v)) for k, v in items]
        if p is not None:
            p["val"]["items"] = norm
        else:
            self._insert_prop(
                {
                    "name": name,
                    "type": ("MapProperty", [("NameProperty", []), ("IntProperty", [])]),
                    "flags": 0,
                    "extra": {},
                    "val": {"num_rem": 0, "items": norm},
                }
            )

    def set_enum(self, name: str, enum_val: str):
        p = self.get_prop(name)
        if p is not None:
            p["val"] = enum_val
        else:
            self._insert_prop(
                {
                    "name": name,
                    "type": (
                        "EnumProperty",
                        [
                            ("EBCS_Difficulty", [("/Script/Bacchus", [])]),
                            ("ByteProperty", []),
                        ],
                    ),
                    "flags": 0,
                    "extra": {},
                    "val": enum_val,
                }
            )

    def get_search_state(self) -> dict:
        p = self.get_prop("SearchState")
        if p is None or not isinstance(p["val"], list):
            return {}
        return {sp["name"]: sp["val"] for sp in p["val"]}

    def set_search_state(
        self,
        b_in_progress: bool,
        player_alcohol: int,
        remaining_search: int,
        max_search: int,
        b_bar_drink_used: bool,
    ):
        sub_props = [
            {
                "name": "bInProgress",
                "type": ("BoolProperty", []),
                "flags": 0x10 if b_in_progress else 0x00,
                "extra": {},
                "val": bool(b_in_progress),
            },
            {
                "name": "PlayerAlcohol",
                "type": ("IntProperty", []),
                "flags": 0,
                "extra": {},
                "val": int(player_alcohol),
            },
            {
                "name": "RemainingSearchCount",
                "type": ("IntProperty", []),
                "flags": 0,
                "extra": {},
                "val": int(remaining_search),
            },
            {
                "name": "MaxSearchCount",
                "type": ("IntProperty", []),
                "flags": 0,
                "extra": {},
                "val": int(max_search),
            },
            {
                "name": "bBarDrinkUsed",
                "type": ("BoolProperty", []),
                "flags": 0x10 if b_bar_drink_used else 0x00,
                "extra": {},
                "val": bool(b_bar_drink_used),
            },
        ]
        p = self.get_prop("SearchState")
        if p is not None:
            p["val"] = sub_props
        else:
            self.properties.append(
                {
                    "name": "SearchState",
                    "type": (
                        "StructProperty",
                        [("BCS_SearchSaveState", [("/Script/Bacchus", [])])],
                    ),
                    "flags": 0,
                    "extra": {},
                    "val": sub_props,
                }
            )

    def _insert_prop(self, prop_dict):
        # Insert before LastSavedTime if present for tidy ordering
        for idx, p in enumerate(self.properties):
            if p["name"] == "LastSavedTime":
                self.properties.insert(idx, prop_dict)
                return
        self.properties.append(prop_dict)


def unlock_all_drinks(doc: GVASDocument):
    cur = list(doc.get_val("UnlockedDrinkIDs", []))
    for did in ALL_DRINK_IDS:
        if did not in cur:
            cur.append(did)
    doc.set_or_add_int_array("UnlockedDrinkIDs", cur)


def unlock_all_skills(doc: GVASDocument, rank: int = 3):
    ranks_map = dict(doc.get_val("SkillItemRanks", {}).get("items", []))
    seen_map = dict(doc.get_val("SeenSkillRanks", {}).get("items", []))
    for sid in ALL_SKILL_ITEM_IDS:
        ranks_map[sid] = max(int(ranks_map.get(sid, 0)), rank)
        seen_map[sid] = max(int(seen_map.get(sid, 0)), rank)
    doc.set_or_add_int_map("SkillItemRanks", sorted(ranks_map.items()))
    doc.set_or_add_int_map("SeenSkillRanks", sorted(seen_map.items()))


def unlock_all_souls(doc: GVASDocument, min_count: int = 1):
    soul_map = dict(doc.get_val("AcquiredSoulCounts", {}).get("items", []))
    for soul_id in ALL_SOUL_IDS:
        soul_map[soul_id] = max(int(soul_map.get(soul_id, 0)), min_count)
    doc.set_or_add_name_int_map("AcquiredSoulCounts", list(soul_map.items()))


def unlock_all_keys(doc: GVASDocument):
    owned = list(doc.get_val("OwnedKeyItemIDs", []))
    ever = list(doc.get_val("EverAcquiredKeyItemIDs", []))
    for k in ALL_KEY_ITEM_IDS:
        if k not in owned:
            owned.append(k)
        if k not in ever:
            ever.append(k)
    doc.set_or_add_name_array("OwnedKeyItemIDs", owned)
    doc.set_or_add_name_array("EverAcquiredKeyItemIDs", ever)


def create_snapshot(save_dir: str, snapshots_dir: str, note: str = "") -> str:
    os.makedirs(snapshots_dir, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    safe_note = "".join(c for c in note if c.isalnum() or c in "-_ ()[]\u4e00-\u9fff").strip()
    folder_name = f"{ts}_{safe_note}" if safe_note else ts
    dest = os.path.join(snapshots_dir, folder_name)
    os.makedirs(dest, exist_ok=True)
    copied = 0
    for fn in ("GameData.sav", "ChallengeData.sav", "SystemData.sav"):
        src = os.path.join(save_dir, fn)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dest, fn))
            copied += 1
    if copied == 0:
        raise FileNotFoundError(f"在 {save_dir} 未找到任何 .sav 存档文件")
    return dest


def list_snapshots(snapshots_dir: str) -> list:
    if not os.path.isdir(snapshots_dir):
        return []
    out = []
    for name in sorted(os.listdir(snapshots_dir), reverse=True):
        full = os.path.join(snapshots_dir, name)
        if not os.path.isdir(full):
            continue
        files = [f for f in ("GameData.sav", "ChallengeData.sav", "SystemData.sav") if os.path.exists(os.path.join(full, f))]
        if files:
            mtime = datetime.datetime.fromtimestamp(os.path.getmtime(full)).strftime("%Y-%m-%d %H:%M:%S")
            out.append({"name": name, "path": full, "files": files, "mtime": mtime})
    return out


def restore_snapshot(snapshot_path: str, save_dir: str, auto_backup_dir: str):
    if not os.path.isdir(snapshot_path):
        raise FileNotFoundError(f"快照目录不存在: {snapshot_path}")
    # Backup current saves first
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    pre_dir = os.path.join(auto_backup_dir, f"pre_restore_{ts}")
    os.makedirs(pre_dir, exist_ok=True)
    for fn in ("GameData.sav", "ChallengeData.sav", "SystemData.sav"):
        cur = os.path.join(save_dir, fn)
        if os.path.exists(cur):
            shutil.copy2(cur, os.path.join(pre_dir, fn))
    for fn in ("GameData.sav", "ChallengeData.sav", "SystemData.sav"):
        src = os.path.join(snapshot_path, fn)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(save_dir, fn))
