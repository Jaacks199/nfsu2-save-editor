// NFSU2 PC Save Editor (20CM format)

const OFFSETS = {
  MAGIC: 0x00,
  TOTAL_LEN: 0x04,
  BLOCK_A_LEN: 0x08,
  BLOCK_B_LEN: 0x0C,
  BLOCK_A_CRC: 0x10,
  BLOCK_B_CRC: 0x14,
  HEADER_CRC: 0x18,
  BODY_START: 0x1C,

  GARAGE_BASE: 0x5868,
  GARAGE_SLOT_COUNT: 5,
  GARAGE_SLOT_SIZE: 0x7F2,

  MONEY: 0xA16A,
  CAREER_STAGE: 0xA175,

  // Relative to each garage car slot
  SLOT_UNIQUES_REL: 0x2E8, // 9 x uint32 LE
  SLOT_UNIQUE_COUNT: 9,
};

// Inclusive [start, end] byte ranges relative to each garage slot, set to 0xFF
const UNLOCK_RANGES = {
  performance: [
    [0x586, 0x58D],
  ],
  body: [
    [0x462, 0x475],
    [0x47E, 0x485],
    [0x59A, 0x5FD],
    [0x61E, 0x64D],
    [0x696, 0x6B1],
    [0x6B6, 0x6BD],
    [0x6C2, 0x6C9],
  ],
  specialties: [
    [0x486, 0x495],
    [0x49A, 0x49D],
    [0x4A2, 0x4AD],
    [0x4B6, 0x4BD],
    [0x5FE, 0x61D],
    [0x7DA, 0x7E1],
  ],
  graphics: [
    [0x4CE, 0x53D],
  ],
};

// Standard IEEE 802.3 CRC-32 lookup table
const CRC32_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) {
      c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
    }
    table[i] = c >>> 0;
  }
  return table;
})();

function crc32(bytes, start, end) {
  let crc = 0xFFFFFFFF;
  for (let i = start; i < end; i++) {
    crc = CRC32_TABLE[(crc ^ bytes[i]) & 0xFF] ^ (crc >>> 8);
  }
  return (crc ^ 0xFFFFFFFF) >>> 0;
}

let originalBuffer = null;
let loadedFileName = 'NFSU2_Save';

const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const selectFileBtn = document.getElementById('selectFileBtn');
const statusCard = document.getElementById('statusCard');
const editorPanel = document.getElementById('editorPanel');
const moneyInput = document.getElementById('moneyInput');
const stageSelect = document.getElementById('stageSelect');
const currentStageText = document.getElementById('currentStageText');
const toastEl = document.getElementById('toast');

function showToast(msg) {
  toastEl.textContent = msg;
  toastEl.classList.remove('hidden');
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => toastEl.classList.add('hidden'), 3500);
}

function downloadBlob(bytes, filename) {
  const blob = new Blob([bytes], { type: 'application/octet-stream' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function validateAndParse(buffer) {
  const bytes = new Uint8Array(buffer);
  const view = new DataView(buffer);

  if (bytes.length < 0xA200) {
    throw new Error(`Arquivo muito pequeno (${bytes.length} bytes). Não parece ser um save de carreira do NFSU2.`);
  }

  const magic = String.fromCharCode(bytes[0], bytes[1], bytes[2], bytes[3]);
  if (magic !== '20CM') {
    throw new Error(`Assinatura inválida ("${magic}"). Esperado "20CM".`);
  }

  const totalLen = view.getUint32(OFFSETS.TOTAL_LEN, true);
  const blockALen = view.getUint32(OFFSETS.BLOCK_A_LEN, true);
  const blockBLen = view.getUint32(OFFSETS.BLOCK_B_LEN, true);

  const storedCrcA = view.getUint32(OFFSETS.BLOCK_A_CRC, true);
  const storedCrcB = view.getUint32(OFFSETS.BLOCK_B_CRC, true);
  const storedCrcH = view.getUint32(OFFSETS.HEADER_CRC, true);

  const blockAStart = OFFSETS.BODY_START;
  const blockAEnd = blockAStart + blockALen;
  const blockBStart = blockAEnd;
  const blockBEnd = blockBStart + blockBLen;

  let crcValid = false;
  if (blockBEnd <= bytes.length) {
    const calcA = crc32(bytes, blockAStart, blockAEnd);
    const calcB = crc32(bytes, blockBStart, blockBEnd);
    const calcH = crc32(bytes, 0x00, 0x18);
    crcValid = (calcA === storedCrcA && calcB === storedCrcB && calcH === storedCrcH);
  }

  const money = view.getInt32(OFFSETS.MONEY, true);
  const stage = view.getUint32(OFFSETS.CAREER_STAGE, true);

  return { magic, totalLen, blockALen, blockBLen, crcValid, money, stage };
}

function handleFile(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    try {
      const info = validateAndParse(reader.result);
      originalBuffer = reader.result;
      loadedFileName = file.name;

      document.getElementById('fileName').textContent = file.name;
      document.getElementById('fileSize').textContent = `${file.size.toLocaleString('pt-BR')} bytes`;
      document.getElementById('fileMagic').textContent = info.magic;

      const crcEl = document.getElementById('crcStatus');
      if (info.crcValid) {
        crcEl.textContent = 'Válidos ✓';
        crcEl.className = 'ok';
      } else {
        crcEl.textContent = 'Divergente (será recalculado)';
        crcEl.className = 'warn';
      }

      moneyInput.value = Math.max(0, info.money);
      currentStageText.textContent = `Estágio ${info.stage}`;
      stageSelect.value = 'keep';

      statusCard.classList.remove('hidden');
      editorPanel.classList.remove('hidden');
      showToast('Save carregado com sucesso!');
    } catch (err) {
      alert(err.message);
    }
  };
  reader.readAsArrayBuffer(file);
}

selectFileBtn.addEventListener('click', (e) => {
  e.stopPropagation();
  fileInput.click();
});
dropZone.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', (e) => handleFile(e.target.files[0]));

dropZone.addEventListener('dragover', (e) => {
  e.preventDefault();
  dropZone.classList.add('dragover');
});
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
dropZone.addEventListener('drop', (e) => {
  e.preventDefault();
  dropZone.classList.remove('dragover');
  handleFile(e.dataTransfer.files[0]);
});

document.querySelectorAll('[data-add-money]').forEach((btn) => {
  btn.addEventListener('click', () => {
    const add = parseInt(btn.dataset.addMoney, 10);
    const curr = parseInt(moneyInput.value || '0', 10);
    moneyInput.value = Math.min(2147483647, curr + add);
  });
});

document.querySelectorAll('[data-set-money]').forEach((btn) => {
  btn.addEventListener('click', () => {
    moneyInput.value = btn.dataset.setMoney;
  });
});

document.getElementById('selectAllUnlocksBtn').addEventListener('click', () => {
  ['chkPerformance', 'chkUniques', 'chkBody', 'chkSpecialties', 'chkGraphics'].forEach((id) => {
    document.getElementById(id).checked = true;
  });
  document.querySelectorAll('.slot-cb').forEach((cb) => (cb.checked = true));
  showToast('Todas as categorias e slots marcados.');
});

document.getElementById('unlockEverythingBtn').addEventListener('click', () => {
  moneyInput.value = 999999999;
  stageSelect.value = '6';
  ['chkPerformance', 'chkUniques', 'chkBody', 'chkSpecialties', 'chkGraphics'].forEach((id) => {
    document.getElementById(id).checked = true;
  });
  document.querySelectorAll('.slot-cb').forEach((cb) => (cb.checked = true));
  showToast('Tudo configurado para liberar 100%! Clique em "Aplicar Alterações e Baixar Save".');
});

document.getElementById('downloadBackupBtn').addEventListener('click', () => {
  if (!originalBuffer) return;
  downloadBlob(new Uint8Array(originalBuffer), `${loadedFileName}.bak`);
});

document.getElementById('saveDownloadBtn').addEventListener('click', () => {
  if (!originalBuffer) return;

  const outBuffer = originalBuffer.slice(0);
  const bytes = new Uint8Array(outBuffer);
  const view = new DataView(outBuffer);

  // 1. Money
  const money = Math.max(0, Math.min(2147483647, parseInt(moneyInput.value || '0', 10)));
  view.setInt32(OFFSETS.MONEY, money, true);

  // 2. Career Stage
  if (stageSelect.value !== 'keep') {
    view.setUint32(OFFSETS.CAREER_STAGE, parseInt(stageSelect.value, 10), true);
  }

  // 3. Garage Slots Unlocks
  const selectedSlots = Array.from(document.querySelectorAll('.slot-cb:checked')).map((cb) =>
    parseInt(cb.value, 10)
  );

  const activeCategories = [];
  if (document.getElementById('chkPerformance').checked) activeCategories.push(...UNLOCK_RANGES.performance);
  if (document.getElementById('chkBody').checked) activeCategories.push(...UNLOCK_RANGES.body);
  if (document.getElementById('chkSpecialties').checked) activeCategories.push(...UNLOCK_RANGES.specialties);
  if (document.getElementById('chkGraphics').checked) activeCategories.push(...UNLOCK_RANGES.graphics);

  const applyUniques = document.getElementById('chkUniques').checked;

  for (const slotIdx of selectedSlots) {
    const slotBase = OFFSETS.GARAGE_BASE + slotIdx * OFFSETS.GARAGE_SLOT_SIZE;

    for (const [relStart, relEnd] of activeCategories) {
      for (let off = slotBase + relStart; off <= slotBase + relEnd; off++) {
        bytes[off] = 0xFF;
      }
    }

    if (applyUniques) {
      const uniqueBase = slotBase + OFFSETS.SLOT_UNIQUES_REL;
      for (let u = 0; u < OFFSETS.SLOT_UNIQUE_COUNT; u++) {
        view.setUint32(uniqueBase + u * 4, 1, true);
      }
    }
  }

  // 4. Recalculate CRC-32 Checksums (Block A, Block B, Header)
  const blockALen = view.getUint32(OFFSETS.BLOCK_A_LEN, true);
  const blockBLen = view.getUint32(OFFSETS.BLOCK_B_LEN, true);
  const blockAStart = OFFSETS.BODY_START;
  const blockAEnd = blockAStart + blockALen;
  const blockBStart = blockAEnd;
  const blockBEnd = blockBStart + blockBLen;

  if (blockBEnd <= bytes.length) {
    view.setUint32(OFFSETS.BLOCK_A_CRC, crc32(bytes, blockAStart, blockAEnd), true);
    view.setUint32(OFFSETS.BLOCK_B_CRC, crc32(bytes, blockBStart, blockBEnd), true);
  }
  view.setUint32(OFFSETS.HEADER_CRC, crc32(bytes, 0x00, 0x18), true);

  downloadBlob(bytes, loadedFileName);
  showToast('Save editado e baixado com checksums CRC-32 recalculados!');
});
