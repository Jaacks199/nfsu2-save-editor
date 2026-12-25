"""Save Editor CLI para Need for Speed: Underground 2 (PC - formato 20CM)."""

from __future__ import annotations

import argparse
import shutil
import struct
import zlib
from pathlib import Path

MAGIC = b"20CM"
HEADER_CRC_END = 0x18
BODY_START = 0x1C

OFFSET_BLOCK_A_LEN = 0x08
OFFSET_BLOCK_B_LEN = 0x0C
OFFSET_BLOCK_A_CRC = 0x10
OFFSET_BLOCK_B_CRC = 0x14
OFFSET_HEADER_CRC = 0x18

GARAGE_BASE = 0x5868
GARAGE_SLOT_COUNT = 5
GARAGE_SLOT_SIZE = 0x7F2
SLOT_UNIQUES_REL = 0x2E8
SLOT_UNIQUE_COUNT = 9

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


def crc32(data: bytes | bytearray | memoryview) -> int:
    """Calcula CRC-32 padrão IEEE 802.3 como inteiro unsigned 32-bit."""
    return zlib.crc32(data) & 0xFFFFFFFF


def recalculate_checksums(buf: bytearray) -> None:
    """Recalcula os CRCs do Bloco A, Bloco B e Cabeçalho no buffer do save."""
    block_a_len, block_b_len = struct.unpack_from("<II", buf, OFFSET_BLOCK_A_LEN)
    block_a_end = BODY_START + block_a_len
    block_b_end = block_a_end + block_b_len

    if block_b_end <= len(buf):
        crc_a = crc32(memoryview(buf)[BODY_START:block_a_end])
        crc_b = crc32(memoryview(buf)[block_a_end:block_b_end])
        struct.pack_into("<II", buf, OFFSET_BLOCK_A_CRC, crc_a, crc_b)

    crc_h = crc32(memoryview(buf)[0x00:HEADER_CRC_END])
    struct.pack_into("<I", buf, OFFSET_HEADER_CRC, crc_h)


def edit_save_bytes(
    raw: bytes,
    *,
    money: int | None = None,
    stage: int | None = None,
    unlock_categories: list[str] | None = None,
    unlock_uniques: bool = False,
    slots: list[int] | None = None,
) -> bytearray:
    """Aplica edições em memória ao arquivo de save 20CM e recalcula os CRCs."""
    if len(raw) < 0xA200 or raw[:4] != MAGIC:
        raise ValueError("Arquivo inválido: assinatura '20CM' não encontrada ou tamanho insuficiente.")

    buf = bytearray(raw)

    if money is not None:
        clamped = max(0, min(2_147_483_647, money))
        struct.pack_into("<i", buf, OFFSET_MONEY, clamped)

    if stage is not None:
        if not 0 <= stage <= 6:
            raise ValueError("O estágio da carreira deve estar entre 0 e 6.")
        struct.pack_into("<I", buf, OFFSET_CAREER_STAGE, stage)

    target_slots = slots if slots is not None else list(range(GARAGE_SLOT_COUNT))
    categories = unlock_categories or []

    for slot_idx in target_slots:
        if not 0 <= slot_idx < GARAGE_SLOT_COUNT:
            raise ValueError(f"Slot inválido: {slot_idx} (esperado 0..4).")
        slot_base = GARAGE_BASE + slot_idx * GARAGE_SLOT_SIZE

        for cat in categories:
            for rel_start, rel_end in UNLOCK_RANGES[cat]:
                for off in range(slot_base + rel_start, slot_base + rel_end + 1):
                    buf[off] = 0xFF

        if unlock_uniques:
            unique_base = slot_base + SLOT_UNIQUES_REL
            for idx in range(SLOT_UNIQUE_COUNT):
                struct.pack_into("<I", buf, unique_base + idx * 4, 1)

    recalculate_checksums(buf)
    return buf


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Save Editor de Need for Speed: Underground 2 (PC - 20CM)."
    )
    parser.add_argument("save_path", type=Path, help="Caminho do arquivo de save do perfil.")
    parser.add_argument("--money", type=int, help="Define o dinheiro (ex: 999999999).")
    parser.add_argument("--stage", type=int, choices=range(0, 7), help="Define o estágio (0 a 6).")
    parser.add_argument(
        "--unlock-all",
        action="store_true",
        help="Libera todas as peças (performance, uniques, carroceria, especialidades, vinis).",
    )
    parser.add_argument("--no-backup", action="store_true", help="Não cria arquivo .bak antes de salvar.")

    args = parser.parse_args()
    raw = args.save_path.read_bytes()

    if not args.no_backup:
        backup_path = args.save_path.with_suffix(args.save_path.suffix + ".bak")
        shutil.copy2(args.save_path, backup_path)
        print(f"Backup criado em: {backup_path}")

    cats = list(UNLOCK_RANGES.keys()) if args.unlock_all else []
    edited = edit_save_bytes(
        raw,
        money=args.money,
        stage=args.stage,
        unlock_categories=cats,
        unlock_uniques=args.unlock_all,
    )
    args.save_path.write_bytes(edited)
    print(f"Save atualizado com sucesso: {args.save_path}")


if __name__ == "__main__":
    main()
