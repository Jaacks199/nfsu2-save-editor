# NFSU2 Save Editor (PC & nfsu2.xyz)

Editor de saves para **Need for Speed: Underground 2** (formato `20CM` e backups `.zip` do `https://nfsu2.xyz/#play`), com interface desktop em **PySide6**, desbloqueio total de peças/uniques, troca entre todos os 49 carros (incluindo chefes) e presets de tunagem no dinamômetro.

---

## 📁 Estrutura do Código-Fonte

Para compartilhar com outras pessoas modificarem o projeto, envie os arquivos abaixo (não é necessário enviar as pastas `build/`, `dist/` ou `__pycache__/`):

- `gui_app.py` — Interface gráfica desktop (PySide6).
- `nfsu2_core.py` — **API principal** de leitura, edição, CRC-32, carros e dinamômetro.
- `nfsu2_editor.py` — Versão CLI (linha de comando).
- `car-donors.json` — Banco binário dos 49 carros e chefes do NFSU2.
- `requirements.txt` — Dependências (`PySide6`, `pyinstaller`).
- `build_exe.bat` — Script para gerar `dist\NFSU2-Save-Editor.exe`.
- `tests/test_editor.py` — Testes unitários.
- `index.html`, `style.css`, `app.js` — Versão web simples (sem `.zip`).

---

## 🚀 Como rodar e recompilar (para desenvolvedores)

1. Instale o **Python 3.10+**.
2. Instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```
3. Rode o aplicativo direto pelo código:
   ```bash
   python gui_app.py
   ```
4. Rode os testes:
   ```bash
   python tests/test_editor.py
   ```
5. Gere um novo `.exe`:
   - Dê um duplo clique em `build_exe.bat`, ou rode:
   ```bash
   python -m PyInstaller --noconfirm --onefile --windowed --add-data "car-donors.json;." --name "NFSU2-Save-Editor" gui_app.py
   ```

---

## 🧩 API Python (`nfsu2_core.py`)

Qualquer script Python pode importar `nfsu2_core` para automatizar edições:

```python
from pathlib import Path
from nfsu2_core import (
    NFSU2Save,
    UNLOCK_RANGES,
    DYNO_PROFILES,
    load_car_donors,
    build_car_hash_index,
)

# 1. Carregar save (aceita arquivo de perfil 20CM ou .zip do nfsu2.xyz)
save = NFSU2Save.from_file(Path("meu_backup.zip"))

# 2. Alterar dinheiro e estágio da carreira (0..6)
save.money = 999_999_999
save.career_stage = 6

# 3. Carregar banco dos 49 carros e colocar um carro no Slot 0 (Slots vão de 0 a 4)
donors = load_car_donors()
save.apply_car_donor(0, donors["Mazda RX7"])

# 4. Liberar todas as peças + 9 Uniques no Slot 0
save.unlock_slot(0, list(UNLOCK_RANGES.keys()), unlock_uniques=True)

# 5. Aplicar tunagem no dinamômetro (ex: Circuit/Sprint/URL em todos os 5 setups)
save.apply_dyno_tune(0, "Circuit / Sprint / URL (Speedrun Grip)")

# 6. Salvar com backup automático e recálculo dos 3 CRC-32
save.save_to_file(Path("meu_backup.zip"), create_backup=True)
```

### Principais Métodos da Classe `NFSU2Save`

| Método / Propriedade | Descrição |
| :--- | :--- |
| `NFSU2Save.from_file(path)` | Abre um save `20CM` ou um `.zip` do `nfsu2.xyz`. |
| `save.money` | Lê/define o dinheiro (`int32` em `0xA16A`). |
| `save.career_stage` | Lê/define o estágio (`0` a `6` em `0xA175`). |
| `save.get_slot_car_hash(slot)` | Retorna o hash do carro no slot (`0..4`). |
| `save.apply_car_donor(slot, blocks)` | Injeta um carro do `car-donors.json` no slot. |
| `save.unlock_slot(slot, categories, unlock_uniques)` | Libera `performance`, `body`, `specialties`, `graphics` e as 9 `uniques`. |
| `save.apply_dyno_tune(slot, profile_name, setup_indices)` | Grava a tunagem no dinamômetro (`+0x354`, 5 setups de 41 bytes). |
| `save.export_slot_bin(slot, dest)` / `import_slot_bin(slot, src)` | Exporta/importa os `0x7F2` bytes de um carro. |
| `save.get_diagnostics()` | Retorna tamanho e os 3 CRC-32 (Bloco A, Bloco B, Cabeçalho). |
| `save.recalculate_checksums()` | Recalcula os 3 CRC-32 manualmente. |
| `save.save_to_file(dest, create_backup=True)` | Salva em arquivo ou `.zip` com backup `.bak`. |
