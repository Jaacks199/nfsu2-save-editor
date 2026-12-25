"""Núcleo binário para leitura e edição de saves de Need for Speed: Underground 2 (PC - 20CM)."""

from __future__ import annotations

import json
import shutil
import struct
import sys
import zipfile
import zlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

MAGIC = b"20CM"
HEADER_CRC_END = 0x18
BODY_START = 0x1C

OFFSET_TOTAL_LEN = 0x04
OFFSET_BLOCK_A_LEN = 0x08
OFFSET_BLOCK_B_LEN = 0x0C
OFFSET_BLOCK_A_CRC = 0x10
OFFSET_BLOCK_B_CRC = 0x14
OFFSET_HEADER_CRC = 0x18

GARAGE_BASE = 0x5868
GARAGE_SLOT_COUNT = 5
GARAGE_SLOT_SIZE = 0x7F2
CAR_TYPE_HASH_REL = 0x01C  # 0x5870 + 0x014 = 0x5884 (slot_base + 0x01C)
SLOT_UNIQUES_REL = 0x2E8
SLOT_UNIQUE_COUNT = 9

DYNO_TUNING_REL = 0x354
DYNO_SETUP_SIZE = 41
DYNO_SETUP_COUNT = 5
DYNO_SETUP_NAMES = ["Circuit", "Drag", "Drift", "Street X", "URL"]
SLOT_BLOCK_OFFSETS = (0x5870, 0x5950, 0x5B20)

OFFSET_MONEY = 0xA16A
OFFSET_CAREER_STAGE = 0xA175

UNLOCK_RANGES: dict[str, list[tuple[int, int]]] = {
    "performance": [
        (0x586, 0x58D),
    ],
    "body": [
        (0x462, 0x475),
        (0x47E, 0x485),
        (0x59A, 0x5FD),
        (0x61E, 0x64D),
        (0x696, 0x6B1),
        (0x6B6, 0x6BD),
        (0x6C2, 0x6C9),
    ],
    "specialties": [
        (0x486, 0x495),
        (0x49A, 0x49D),
        (0x4A2, 0x4AD),
        (0x4B6, 0x4BD),
        (0x5FE, 0x61D),
        (0x7DA, 0x7E1),
    ],
    "graphics": [
        (0x4CE, 0x53D),
    ],
}

BOSS_CARS_GUIDE = [
    ("NFSU2 — Caleb Reece (Chefe Final)", "Pontiac GTO (Final Boss)", "Disponível na lista de carros para injetar direto no slot!"),
    ("NFSU2 — Rachel Teller (Intro)", "Nissan 350Z RACHEL", "Disponível na lista de carros para injetar direto no slot!"),
    ("NFSU2 — Nikki Morris", "Ford Mustang GT 'Nikki'", "Disponível na lista de carros para injetar direto no slot!"),
    ("NFSU1 — Eddie (Chefe Final)", "Nissan Skyline R34", "Carro base disponível; bodykit Mantis 1:1 exige mod Binary"),
    ("NFSU1 — Melissa", "Nissan 350Z", "Carro base disponível; vinis originais exigem mod"),
    ("NFSU1 — Samantha", "Honda Civic Si Coupe (US ONLY)", "Carro base disponível; vinil exclusivo exige mod"),
    ("NFSU1 — Kurt", "Mazda RX7", "Carro base disponível; vinis originais exigem mod"),
    ("NFSU1 — Chad", "Toyota Celica", "Carro base disponível; vinis originais exigem mod"),
]

BEST_CARS_BY_CLASS = [
    ("Circuit / Sprint / URL / Outrun", "Toyota Trueno AE86 (Corolla)", "Melhor carro do jogo para curvas e speedrun (não instale diferencial/câmbio 6 marchas para manter o glitch de aderência)."),
    ("Street X", "Toyota Trueno AE86 (Corolla) / Opel Corsa", "Domina pistas travadas pela rotação rápida e tração em baixa velocidade."),
    ("Drag", "Nissan 240SX / Mazda RX-7", "Excelente faixa de RPM alta e arrancada explosiva de 0-100 mph."),
    ("Drift", "Mazda RX-7 / Mazda Miata MX-5", "Tração traseira leve e fácil de manter ângulo alto e multiplicador."),
    ("Melhor Geral (All-Rounder RWD)", "Mazda RX-7", "Ótimo equilíbrio entre velocidade final, curvas e aceleração em todas as modalidades."),
    ("Speedrun Any% (Zerar mais rápido)", "Toyota Corolla (AE86) + Nissan 240SX/RX-7", "Corolla para Circuit/Sprint/URL/Street X + truque de hidráulica na largada."),
]

# Perfis de tunagem no dinamômetro (41 bytes por setup, escala 0..200 onde 100 = neutro)
# Índices: 0..8 suspensão/direção, 9..15 marchas (100=manter neutro), 16..17 NOS, 18 freio,
# 19..20 aderência dianteira/traseira, 21..22 downforce dianteiro/traseiro, 23..31 ECU, 32..40 Turbo.
DYNO_PROFILES: dict[str, dict[int, int]] = {
    "Circuit / Sprint / URL (Speedrun Grip)": {
        0: 130, 1: 130, 2: 180, 3: 25,
        4: 200, 5: 10,  6: 10,  7: 195, 8: 200,
        16: 0,  17: 200, 18: 105,
        19: 200, 20: 200, 21: 200, 22: 200,
        23: 60, 24: 70, 25: 85, 26: 110, 27: 140, 28: 175, 29: 200, 30: 200, 31: 200,
        32: 60, 33: 75, 34: 95, 35: 125, 36: 160, 37: 190, 38: 200, 39: 200, 40: 200,
    },
    "Street X (Curvas Travadas)": {
        0: 140, 1: 140, 2: 200, 3: 20,
        4: 200, 5: 0,   6: 0,   7: 200, 8: 200,
        16: 0,  17: 200, 18: 110,
        19: 200, 20: 200, 21: 200, 22: 200,
        23: 80, 24: 95, 25: 115, 26: 140, 27: 165, 28: 190, 29: 200, 30: 200, 31: 200,
        32: 80, 33: 100, 34: 120, 35: 150, 36: 175, 37: 195, 38: 200, 39: 200, 40: 200,
    },
    "Drag (Arrancada / Velocidade Final)": {
        0: 110, 1: 110, 2: 120, 3: 0,
        4: 180, 5: 20,  6: 20,  7: 200, 8: 140,
        16: 0,  17: 200, 18: 100,
        19: 200, 20: 200, 21: 80,  22: 80,
        23: 50, 24: 65, 25: 85, 26: 115, 27: 150, 28: 185, 29: 200, 30: 200, 31: 200,
        32: 50, 33: 70, 34: 90, 35: 125, 36: 165, 37: 195, 38: 200, 39: 200, 40: 200,
    },
    "Drift (Traseira Solta / Torque Baixo-Médio)": {
        0: 70,  1: 70,  2: 60,  3: 40,
        4: 160, 5: 160, 6: 60,  7: 120, 8: 200,
        16: 0,  17: 200, 18: 75,
        19: 190, 20: 10,  21: 120, 22: 15,
        23: 180, 24: 200, 25: 200, 26: 190, 27: 160, 28: 130, 29: 110, 30: 100, 31: 100,
        32: 170, 33: 195, 34: 200, 35: 185, 36: 155, 37: 125, 38: 105, 39: 100, 40: 100,
    },
}


def _resource_path(filename: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / filename


def load_car_donors() -> dict[str, list[tuple[int, bytes]]]:
    """Carrega o banco de carros (49 modelos/chefes) de car-donors.json."""
    donor_path = _resource_path("car-donors.json")
    if not donor_path.exists():
        return {}
    raw: dict[str, list[dict[str, object]]] = json.loads(donor_path.read_text(encoding="utf-8"))
    parsed: dict[str, list[tuple[int, bytes]]] = {}
    for name, blocks in raw.items():
        slot_blocks: list[tuple[int, bytes]] = []
        for b in blocks:
            off = int(b["off"])  # type: ignore[arg-type]
            if off in SLOT_BLOCK_OFFSETS:
                slot_blocks.append((off, bytes.fromhex(str(b["hex"]))))
        if len(slot_blocks) == len(SLOT_BLOCK_OFFSETS):
            parsed[name.strip()] = slot_blocks
    return parsed


def build_car_hash_index(donors: dict[str, list[tuple[int, bytes]]]) -> dict[int, str]:
    """Mapeia o car type hash (+0x014) para o nome do carro."""
    index: dict[int, str] = {}
    for name, blocks in donors.items():
        for off, raw_bytes in blocks:
            if off == 0x5870 and len(raw_bytes) >= 0x14 + 4:
                car_hash = struct.unpack_from("<I", raw_bytes, 0x14)[0]
                if car_hash != 0 and car_hash not in index:
                    index[car_hash] = name
    return index


@dataclass
class SaveDiagnostics:
    file_size: int
    total_len: int
    block_a_len: int
    block_b_len: int
    stored_crc_a: int
    calc_crc_a: int
    stored_crc_b: int
    calc_crc_b: int
    stored_crc_h: int
    calc_crc_h: int

    @property
    def all_valid(self) -> bool:
        return (
            self.stored_crc_a == self.calc_crc_a
            and self.stored_crc_b == self.calc_crc_b
            and self.stored_crc_h == self.calc_crc_h
        )


@dataclass
class GarageSlotSummary:
    index: int
    has_data: bool
    uniques_active: int
    performance_unlocked: bool


def crc32(data: bytes | bytearray | memoryview) -> int:
    """Calcula CRC-32 padrão IEEE 802.3 (unsigned 32-bit)."""
    return zlib.crc32(data) & 0xFFFFFFFF


class NFSU2Save:
    """Representa um arquivo de save 20CM carregado em memória."""

    def __init__(
        self,
        raw: bytes,
        source_path: Path | None = None,
        zip_entry_name: str | None = None,
    ) -> None:
        if len(raw) < 0xA200 or raw[:4] != MAGIC:
            raise ValueError(
                "Arquivo inválido: assinatura '20CM' não encontrada ou arquivo muito pequeno."
            )
        self.data = bytearray(raw)
        self.source_path = source_path
        self.zip_entry_name = zip_entry_name

    @classmethod
    def from_file(cls, path: Path) -> "NFSU2Save":
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path, "r") as zf:
                for info in zf.infolist():
                    if info.is_dir() or info.file_size < 0xA200:
                        continue
                    raw = zf.read(info.filename)
                    if raw[:4] == MAGIC:
                        return cls(raw, source_path=path, zip_entry_name=info.filename)
            raise ValueError(
                "Nenhum arquivo de save '20CM' encontrado dentro do .zip."
            )
        return cls(path.read_bytes(), source_path=path)

    def get_diagnostics(self) -> SaveDiagnostics:
        total_len, block_a_len, block_b_len = struct.unpack_from("<III", self.data, OFFSET_TOTAL_LEN)
        stored_a, stored_b, stored_h = struct.unpack_from("<III", self.data, OFFSET_BLOCK_A_CRC)

        block_a_end = BODY_START + block_a_len
        block_b_end = block_a_end + block_b_len

        if block_b_end <= len(self.data):
            calc_a = crc32(memoryview(self.data)[BODY_START:block_a_end])
            calc_b = crc32(memoryview(self.data)[block_a_end:block_b_end])
        else:
            calc_a = 0
            calc_b = 0

        calc_h = crc32(memoryview(self.data)[0x00:HEADER_CRC_END])
        return SaveDiagnostics(
            file_size=len(self.data),
            total_len=total_len,
            block_a_len=block_a_len,
            block_b_len=block_b_len,
            stored_crc_a=stored_a,
            calc_crc_a=calc_a,
            stored_crc_b=stored_b,
            calc_crc_b=calc_b,
            stored_crc_h=stored_h,
            calc_crc_h=calc_h,
        )

    @property
    def money(self) -> int:
        return struct.unpack_from("<i", self.data, OFFSET_MONEY)[0]

    @money.setter
    def money(self, value: int) -> None:
        clamped = max(0, min(2_147_483_647, int(value)))
        struct.pack_into("<i", self.data, OFFSET_MONEY, clamped)

    @property
    def career_stage(self) -> int:
        return struct.unpack_from("<I", self.data, OFFSET_CAREER_STAGE)[0]

    @career_stage.setter
    def career_stage(self, value: int) -> None:
        if not 0 <= value <= 6:
            raise ValueError("Estágio da carreira deve estar entre 0 e 6.")
        struct.pack_into("<I", self.data, OFFSET_CAREER_STAGE, int(value))

    def _slot_base(self, slot_idx: int) -> int:
        if not 0 <= slot_idx < GARAGE_SLOT_COUNT:
            raise ValueError(f"Slot inválido: {slot_idx} (esperado 0..4).")
        return GARAGE_BASE + slot_idx * GARAGE_SLOT_SIZE

    def get_slot_car_hash(self, slot_idx: int) -> int:
        base = self._slot_base(slot_idx)
        return struct.unpack_from("<I", self.data, base + CAR_TYPE_HASH_REL)[0]

    def apply_car_donor(
        self,
        slot_idx: int,
        donor_blocks: list[tuple[int, bytes]],
    ) -> None:
        """Injeta qualquer um dos 49 carros (ou chefes do NFSU2) no slot informado."""
        base = self._slot_base(slot_idx)
        for abs_off_slot0, raw_bytes in donor_blocks:
            rel_off = abs_off_slot0 - GARAGE_BASE
            self.data[base + rel_off : base + rel_off + len(raw_bytes)] = raw_bytes

    def apply_dyno_tune(
        self,
        slot_idx: int,
        profile_name: str,
        setup_indices: list[int] | None = None,
    ) -> None:
        """Aplica um perfil de tunagem no dinamômetro (Circuit, Drag, Drift, Street X, URL)."""
        if profile_name not in DYNO_PROFILES:
            raise ValueError(f"Perfil de dinamômetro desconhecido: {profile_name}")
        profile = DYNO_PROFILES[profile_name]
        base = self._slot_base(slot_idx)
        targets = setup_indices if setup_indices is not None else list(range(DYNO_SETUP_COUNT))
        for setup_idx in targets:
            if not 0 <= setup_idx < DYNO_SETUP_COUNT:
                raise ValueError(f"Setup de dinamômetro inválido: {setup_idx}")
            setup_base = base + DYNO_TUNING_REL + setup_idx * DYNO_SETUP_SIZE
            for byte_idx, val in profile.items():
                self.data[setup_base + byte_idx] = max(0, min(200, val))

    def get_slot_summary(self, slot_idx: int) -> GarageSlotSummary:
        base = self._slot_base(slot_idx)
        slot_bytes = self.data[base : base + GARAGE_SLOT_SIZE]
        has_data = any(b != 0 for b in slot_bytes[:64])
        uniques = struct.unpack_from(f"<{SLOT_UNIQUE_COUNT}I", self.data, base + SLOT_UNIQUES_REL)
        uniques_active = sum(1 for u in uniques if u != 0)
        perf_unlocked = all(b == 0xFF for b in self.data[base + 0x586 : base + 0x58E])
        return GarageSlotSummary(
            index=slot_idx,
            has_data=has_data,
            uniques_active=uniques_active,
            performance_unlocked=perf_unlocked,
        )

    def unlock_slot(
        self,
        slot_idx: int,
        categories: list[str],
        unlock_uniques: bool = True,
    ) -> None:
        base = self._slot_base(slot_idx)
        for cat in categories:
            for rel_start, rel_end in UNLOCK_RANGES[cat]:
                for off in range(base + rel_start, base + rel_end + 1):
                    self.data[off] = 0xFF

        if unlock_uniques:
            unique_base = base + SLOT_UNIQUES_REL
            for idx in range(SLOT_UNIQUE_COUNT):
                struct.pack_into("<I", self.data, unique_base + idx * 4, 1)

    def export_slot_bin(self, slot_idx: int, dest_path: Path) -> None:
        base = self._slot_base(slot_idx)
        dest_path.write_bytes(bytes(self.data[base : base + GARAGE_SLOT_SIZE]))

    def import_slot_bin(self, slot_idx: int, src_path: Path) -> None:
        raw_slot = src_path.read_bytes()
        if len(raw_slot) != GARAGE_SLOT_SIZE:
            raise ValueError(
                f"Arquivo de carro inválido: esperado {GARAGE_SLOT_SIZE} bytes, recebido {len(raw_slot)} bytes."
            )
        base = self._slot_base(slot_idx)
        self.data[base : base + GARAGE_SLOT_SIZE] = raw_slot

    def recalculate_checksums(self) -> None:
        block_a_len, block_b_len = struct.unpack_from("<II", self.data, OFFSET_BLOCK_A_LEN)
        block_a_end = BODY_START + block_a_len
        block_b_end = block_a_end + block_b_len

        if block_b_end <= len(self.data):
            crc_a = crc32(memoryview(self.data)[BODY_START:block_a_end])
            crc_b = crc32(memoryview(self.data)[block_a_end:block_b_end])
            struct.pack_into("<II", self.data, OFFSET_BLOCK_A_CRC, crc_a, crc_b)

        crc_h = crc32(memoryview(self.data)[0x00:HEADER_CRC_END])
        struct.pack_into("<I", self.data, OFFSET_HEADER_CRC, crc_h)

    def save_to_file(self, dest_path: Path, create_backup: bool = True) -> Path | None:
        self.recalculate_checksums()
        backup_path: Path | None = None
        if create_backup and dest_path.exists():
            backup_dir = dest_path.parent / "backups_nfsu2_editor"
            backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = backup_dir / f"{dest_path.name}_{stamp}.bak"
            shutil.copy2(dest_path, backup_path)

        if self.zip_entry_name and dest_path.suffix.lower() == ".zip":
            source_zip = self.source_path if (self.source_path and self.source_path.exists()) else dest_path
            other_entries: list[tuple[zipfile.ZipInfo, bytes]] = []
            if source_zip.exists():
                with zipfile.ZipFile(source_zip, "r") as zf_in:
                    for info in zf_in.infolist():
                        if info.filename != self.zip_entry_name:
                            other_entries.append((info, zf_in.read(info.filename)))
            with zipfile.ZipFile(dest_path, "w", compression=zipfile.ZIP_DEFLATED) as zf_out:
                for info, content in other_entries:
                    zf_out.writestr(info, content)
                zf_out.writestr(self.zip_entry_name, bytes(self.data))
        else:
            dest_path.write_bytes(self.data)
        return backup_path


def find_default_saves() -> list[Path]:
    """Procura saves de perfil na pasta padrão do NFSU2 no Windows."""
    local_app_data = Path.home() / "AppData" / "Local" / "NFS Underground 2"
    if not local_app_data.exists():
        return []
    found: list[Path] = []
    for folder in local_app_data.iterdir():
        if not folder.is_dir():
            continue
        candidate = folder / folder.name
        if candidate.is_file() and candidate.stat().st_size >= 0xA200:
            found.append(candidate)
    return found
