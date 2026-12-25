"""Interface Desktop em PySide6 para o NFSU2 Save Editor (estilo NFS MW Save Editor)."""

from __future__ import annotations

import sys
import urllib.parse
import webbrowser
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from nfsu2_core import (
    BEST_CARS_BY_CLASS,
    BOSS_CARS_GUIDE,
    DYNO_PROFILES,
    DYNO_SETUP_NAMES,
    GARAGE_SLOT_COUNT,
    NFSU2Save,
    UNLOCK_RANGES,
    build_car_hash_index,
    find_default_saves,
    load_car_donors,
)

DARK_QSS = """
QMainWindow, QWidget {
    background-color: #0e1118;
    color: #e2e8f0;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}
QListWidget#Sidebar {
    background-color: #141926;
    border: 1px solid #232b3e;
    border-radius: 10px;
    padding: 6px;
    outline: 0;
}
QListWidget#Sidebar::item {
    padding: 11px 14px;
    border-radius: 8px;
    margin-bottom: 4px;
    color: #94a3b8;
    font-weight: 600;
}
QListWidget#Sidebar::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}
QGroupBox {
    background-color: #151a26;
    border: 1px solid #263044;
    border-radius: 10px;
    margin-top: 14px;
    padding: 14px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #93c5fd;
}
QSpinBox, QComboBox {
    background-color: #1d2436;
    border: 1px solid #2f3b54;
    border-radius: 6px;
    padding: 6px 10px;
    color: #f8fafc;
}
QPushButton {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 7px 14px;
    font-weight: 600;
    color: #f1f5f9;
}
QPushButton:hover { background-color: #293548; }
QPushButton#PrimaryBtn {
    background-color: #2563eb;
    border-color: #3b82f6;
}
QPushButton#PrimaryBtn:hover { background-color: #1d4ed8; }
QPushButton#AccentBtn {
    background-color: #f59e0b;
    border-color: #fbbf24;
    color: #111827;
}
QPushButton#AccentBtn:hover { background-color: #d97706; }
QPushButton#SuccessBtn {
    background-color: #10b981;
    border-color: #34d399;
    color: #052e16;
}
QPushButton#SuccessBtn:hover { background-color: #059669; }
QTableWidget {
    background-color: #151a26;
    border: 1px solid #263044;
    border-radius: 8px;
    gridline-color: #263044;
}
QHeaderView::section {
    background-color: #1c2333;
    color: #93c5fd;
    padding: 6px;
    border: none;
    font-weight: 600;
}
"""


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("NFSU2 Save Editor v1.0 — Dinheiro, Tunagem & Garagem")
        self.resize(980, 660)
        self.setAcceptDrops(True)

        self.current_save: NFSU2Save | None = None
        self.current_path: Path | None = None
        self.car_donors = load_car_donors()
        self.car_hash_index = build_car_hash_index(self.car_donors)

        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(12)

        # Top Bar
        top_bar = QHBoxLayout()
        self.file_label = QLabel("Nenhum save carregado (arraste o arquivo para cá ou clique em Abrir)")
        self.file_label.setStyleSheet("color: #94a3b8; font-weight: 600;")

        open_btn = QPushButton("📁 Abrir Save...")
        open_btn.setObjectName("PrimaryBtn")
        open_btn.clicked.connect(self.open_file_dialog)

        detect_btn = QPushButton("🔍 Detectar Perfil")
        detect_btn.clicked.connect(self.auto_detect_save)

        self.save_btn = QPushButton("💾 Salvar Alterações")
        self.save_btn.setObjectName("SuccessBtn")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self.save_changes)

        top_bar.addWidget(self.file_label, stretch=1)
        top_bar.addWidget(detect_btn)
        top_bar.addWidget(open_btn)
        top_bar.addWidget(self.save_btn)
        main_layout.addLayout(top_bar)

        # Body: Sidebar + Stacked Pages
        body = QHBoxLayout()
        self.sidebar = QListWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(210)
        self.sidebar.addItems([
            "👤 Perfil & Dinheiro",
            "⚡ Carreira & Desbloqueios",
            "🚗 Garagem & Todos os Carros",
            "🎛️ Dinamômetro & Meta",
            "🛡️ Integridade CRC-32",
        ])
        self.sidebar.currentRowChanged.connect(self._switch_page)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_profile_page())
        self.pages.addWidget(self._build_unlocks_page())
        self.pages.addWidget(self._build_garage_page())
        self.pages.addWidget(self._build_dyno_page())
        self.pages.addWidget(self._build_integrity_page())

        body.addWidget(self.sidebar)
        body.addWidget(self.pages, stretch=1)
        main_layout.addLayout(body, stretch=1)

        self.sidebar.setCurrentRow(0)

    def _switch_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)

    # ---------------- Pages ----------------
    def _build_profile_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        box = QGroupBox("Dinheiro & Estágio da Carreira")
        form = QFormLayout(box)

        self.money_spin = QSpinBox()
        self.money_spin.setRange(0, 2_147_483_647)
        self.money_spin.setSingleStep(10_000)

        quick_row = QHBoxLayout()
        for label, val in [("+100.000", 100_000), ("1 Milhão", 1_000_000), ("999.999.999", 999_999_999)]:
            b = QPushButton(label)
            if label == "+100.000":
                b.clicked.connect(lambda _=False, v=val: self.money_spin.setValue(min(2_147_483_647, self.money_spin.value() + v)))
            else:
                b.clicked.connect(lambda _=False, v=val: self.money_spin.setValue(v))
            quick_row.addWidget(b)

        self.stage_combo = QComboBox()
        self.stage_combo.addItems([
            "0 — Intro",
            "1 — Estágio 1",
            "2 — Estágio 2",
            "3 — Estágio 3",
            "4 — Estágio 4",
            "5 — Estágio 5",
            "6 — Pós-Carreira (Tudo Liberado)",
        ])

        form.addRow("Dinheiro (Cash):", self.money_spin)
        form.addRow("Atalhos:", quick_row)
        form.addRow("Estágio da Carreira:", self.stage_combo)
        layout.addWidget(box)

        quick_all_box = QGroupBox("Ação Rápida (1 Clique)")
        q_layout = QVBoxLayout(quick_all_box)
        desc = QLabel(
            "Define dinheiro para 999.999.999, Estágio 6 (Pós-Carreira) e libera todas as "
            "peças de motor, uniques, carroceria, especialidades e vinis nos 5 slots da garagem."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #94a3b8;")
        unlock_all_btn = QPushButton("⚡ Liberar Tudo (100%) + Dinheiro Máximo")
        unlock_all_btn.setObjectName("AccentBtn")
        unlock_all_btn.clicked.connect(self.apply_unlock_everything)
        q_layout.addWidget(desc)
        q_layout.addWidget(unlock_all_btn)
        layout.addWidget(quick_all_box)

        layout.addStretch(1)
        return page

    def _build_unlocks_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        slots_box = QGroupBox("Slots da Garagem para Aplicar")
        s_layout = QHBoxLayout(slots_box)
        self.slot_checks: list[QCheckBox] = []
        for i in range(GARAGE_SLOT_COUNT):
            cb = QCheckBox(f"Slot {i + 1}")
            cb.setChecked(True)
            self.slot_checks.append(cb)
            s_layout.addWidget(cb)
        layout.addWidget(slots_box)

        cats_box = QGroupBox("Categorias de Peças e Tunagem")
        c_layout = QVBoxLayout(cats_box)
        self.chk_perf = QCheckBox("Peças de Performance & Tunagem de Motor (Motor, Turbo, ECU, Transmissão, NOS, etc.)")
        self.chk_uniques = QCheckBox("9 Peças Uniques de Outrun (Unique Performance Upgrades)")
        self.chk_body = QCheckBox("Partes de Carroceria / Body Parts (Para-choques, Spoilers, Capôs, Faróis, etc.)")
        self.chk_spec = QCheckBox("Especialidades (Neon, Portas, Som, Hidráulica, Spinners, etc.)")
        self.chk_gfx = QCheckBox("Vinis e Adesivos (Graphics & Decals)")
        for cb in (self.chk_perf, self.chk_uniques, self.chk_body, self.chk_spec, self.chk_gfx):
            cb.setChecked(True)
            c_layout.addWidget(cb)

        apply_btn = QPushButton("✅ Aplicar Desbloqueios Selecionados nos Slots")
        apply_btn.setObjectName("PrimaryBtn")
        apply_btn.clicked.connect(self.apply_selected_unlocks)
        c_layout.addWidget(apply_btn)
        layout.addWidget(cats_box)
        layout.addStretch(1)
        return page

    def _build_garage_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        slots_box = QGroupBox("Slots da Garagem (Exportar / Importar Carros .bin e Tunagem)")
        grid = QGridLayout(slots_box)
        self.slot_status_labels: list[QLabel] = []

        for i in range(GARAGE_SLOT_COUNT):
            lbl = QLabel(f"Slot {i + 1}: —")
            self.slot_status_labels.append(lbl)
            btn_max = QPushButton("⚡ Tunagem Máx + Uniques")
            btn_max.clicked.connect(lambda _=False, idx=i: self.max_single_slot(idx))
            btn_exp = QPushButton("📤 Exportar .bin")
            btn_exp.clicked.connect(lambda _=False, idx=i: self.export_slot(idx))
            btn_imp = QPushButton("📥 Importar .bin")
            btn_imp.clicked.connect(lambda _=False, idx=i: self.import_slot(idx))

            grid.addWidget(lbl, i, 0)
            grid.addWidget(btn_max, i, 1)
            grid.addWidget(btn_exp, i, 2)
            grid.addWidget(btn_imp, i, 3)

        layout.addWidget(slots_box)

        add_car_box = QGroupBox("Adicionar / Trocar Qualquer Carro do NFSU2 (49 Modelos e Chefes)")
        add_form = QHBoxLayout(add_car_box)
        self.donor_slot_combo = QComboBox()
        self.donor_slot_combo.addItems([f"Slot {i + 1}" for i in range(GARAGE_SLOT_COUNT)])
        self.donor_car_combo = QComboBox()
        if self.car_donors:
            self.donor_car_combo.addItems(sorted(self.car_donors.keys()))
        else:
            self.donor_car_combo.addItem("(car-donors.json não encontrado)")
        add_car_btn = QPushButton("➕ Colocar Carro no Slot (+ Perf & Uniques)")
        add_car_btn.setObjectName("PrimaryBtn")
        add_car_btn.clicked.connect(self.inject_selected_car)
        add_form.addWidget(self.donor_slot_combo)
        add_form.addWidget(self.donor_car_combo, stretch=1)
        add_form.addWidget(add_car_btn)
        layout.addWidget(add_car_box)

        guide_box = QGroupBox("Referência: Carros dos Chefes (NFSU2 & NFSU1)")
        g_layout = QVBoxLayout(guide_box)
        note = QLabel(
            "Dica: Para carros exclusivos do NFSU2 (Caleb, Rachel) ou de outros saves, use 'Importar .bin' acima. "
            "Para os chefes do NFSU1 (Eddie, Melissa, etc.), os carros base existem no NFSU2, mas os bodykits/vinis "
            "1:1 exclusivos do NFSU1 exigem mods externos (ex: Binary / GLOBALB.LZC)."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #94a3b8;")
        g_layout.addWidget(note)

        table = QTableWidget(len(BOSS_CARS_GUIDE), 3)
        table.setHorizontalHeaderLabels(["Chefe / Origem", "Carro Base", "Observação no NFSU2"])
        for row, (boss, car, obs) in enumerate(BOSS_CARS_GUIDE):
            table.setItem(row, 0, QTableWidgetItem(boss))
            table.setItem(row, 1, QTableWidgetItem(car))
            table.setItem(row, 2, QTableWidgetItem(obs))
        table.resizeColumnsToContents()
        g_layout.addWidget(table)
        layout.addWidget(guide_box, stretch=1)
        return page

    def _build_dyno_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        tune_box = QGroupBox("Aplicar Tunagem Speedrun no Dinamômetro + Performance")
        form = QFormLayout(tune_box)

        self.dyno_slot_combo = QComboBox()
        self.dyno_slot_combo.addItems([f"Slot {i + 1}" for i in range(GARAGE_SLOT_COUNT)])

        self.dyno_profile_combo = QComboBox()
        self.dyno_profile_combo.addItems(list(DYNO_PROFILES.keys()))

        self.dyno_target_combo = QComboBox()
        self.dyno_target_combo.addItem("Todos os 5 setups (Circuit, Drag, Drift, Street X, URL)")
        for idx, name in enumerate(DYNO_SETUP_NAMES):
            self.dyno_target_combo.addItem(f"Somente {idx} — {name}")

        apply_dyno_btn = QPushButton("🎛️ Aplicar Tunagem no Dinamômetro + Performance Nível 3 + Uniques")
        apply_dyno_btn.setObjectName("AccentBtn")
        apply_dyno_btn.clicked.connect(self.apply_dyno_preset_to_slot)

        form.addRow("Slot da Garagem:", self.dyno_slot_combo)
        form.addRow("Receita de Tunagem:", self.dyno_profile_combo)
        form.addRow("Modalidade no Dinamômetro:", self.dyno_target_combo)
        form.addRow(apply_dyno_btn)
        layout.addWidget(tune_box)

        quick_meta_box = QGroupBox("Atalhos Rápidos (Carros Meta + Tunagem Pronta no Slot Selecionado)")
        qm_layout = QGridLayout(quick_meta_box)
        presets = [
            ("🏆 Corolla AE86 (Speedrun Circuit/Sprint/URL)", "Toyota Trueno AE86 (Corolla)", "Circuit / Sprint / URL (Speedrun Grip)"),
            ("🔥 Mazda RX-7 (Sprint / URL / All-Rounder)", "Mazda RX7", "Circuit / Sprint / URL (Speedrun Grip)"),
            ("💨 Nissan 240SX (Melhor Drag)", "Nissan 240SX", "Drag (Arrancada / Velocidade Final)"),
            ("🌀 Mazda RX-7 (Melhor Drift)", "Mazda RX7", "Drift (Traseira Solta / Torque Baixo-Médio)"),
            ("👑 Pontiac GTO do Caleb (Final Boss)", "Pontiac GTO (Final Boss)", "Circuit / Sprint / URL (Speedrun Grip)"),
            ("💚 Nissan 350Z da Rachel", "Nissan 350Z RACHEL", "Circuit / Sprint / URL (Speedrun Grip)"),
        ]
        for idx, (label, car_name, dyno_name) in enumerate(presets):
            btn = QPushButton(label)
            btn.clicked.connect(
                lambda _=False, c=car_name, d=dyno_name: self.quick_apply_meta_car(c, d)
            )
            qm_layout.addWidget(btn, idx // 2, idx % 2)
        layout.addWidget(quick_meta_box)

        best_box = QGroupBox("Melhores Carros por Classe / Modalidade (Speedrun & Meta)")
        b_layout = QVBoxLayout(best_box)
        table = QTableWidget(len(BEST_CARS_BY_CLASS), 3)
        table.setHorizontalHeaderLabels(["Classe / Modalidade", "Melhor Carro", "Por que é o melhor / Dica"])
        for row, (cls_name, car, tip) in enumerate(BEST_CARS_BY_CLASS):
            table.setItem(row, 0, QTableWidgetItem(cls_name))
            table.setItem(row, 1, QTableWidgetItem(car))
            table.setItem(row, 2, QTableWidgetItem(tip))
        table.resizeColumnsToContents()
        b_layout.addWidget(table)

        web_row = QHBoxLayout()
        btn_search_dyno = QPushButton("🌐 Pesquisar Tunagem Dinamômetro no Navegador")
        btn_search_dyno.clicked.connect(
            lambda: self.open_web_search("Need for Speed Underground 2 dyno tuning guide sprint circuit drag drift")
        )
        btn_search_sr = QPushButton("🌐 Pesquisar Speedrun & Performance no Navegador")
        btn_search_sr.clicked.connect(
            lambda: self.open_web_search("Need for Speed Underground 2 speedrun best car tuning performance")
        )
        web_row.addWidget(btn_search_dyno)
        web_row.addWidget(btn_search_sr)
        b_layout.addLayout(web_row)

        layout.addWidget(best_box, stretch=1)
        return page

    def _build_integrity_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        box = QGroupBox("Diagnóstico de Checksums CRC-32 (Bloco A, Bloco B e Cabeçalho)")
        form = QFormLayout(box)

        self.diag_size = QLabel("—")
        self.diag_crc_a = QLabel("—")
        self.diag_crc_b = QLabel("—")
        self.diag_crc_h = QLabel("—")
        form.addRow("Tamanho do arquivo:", self.diag_size)
        form.addRow("CRC-32 Bloco A (0x10):", self.diag_crc_a)
        form.addRow("CRC-32 Bloco B (0x14):", self.diag_crc_b)
        form.addRow("CRC-32 Cabeçalho (0x18):", self.diag_crc_h)

        recalc_btn = QPushButton("🔄 Recalcular Checksums Agora")
        recalc_btn.clicked.connect(self.recalculate_only)
        form.addRow(recalc_btn)

        layout.addWidget(box)
        layout.addStretch(1)
        return page

    # ---------------- Actions ----------------
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        if urls:
            self.load_save(Path(urls[0].toLocalFile()))

    def open_file_dialog(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar Save do NFSU2 ou Backup .zip (nfsu2.xyz)",
            "",
            "Saves e Backups (*.zip *);;Todos os arquivos (*)",
        )
        if path_str:
            self.load_save(Path(path_str))

    def auto_detect_save(self) -> None:
        saves = find_default_saves()
        if not saves:
            QMessageBox.information(
                self,
                "Nenhum perfil encontrado",
                "Não encontrei saves em %LOCALAPPDATA%\\NFS Underground 2. Use 'Abrir Save...' manualmente.",
            )
            return
        self.load_save(saves[0])

    def load_save(self, path: Path) -> None:
        try:
            save = NFSU2Save.from_file(path)
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao abrir save", str(exc))
            return

        self.current_save = save
        self.current_path = path
        if save.zip_entry_name:
            self.file_label.setText(f"Backup ZIP (nfsu2.xyz): {path.name} → [{save.zip_entry_name}]")
        else:
            self.file_label.setText(f"Save ativo: {path}")
        self.file_label.setStyleSheet("color: #34d399; font-weight: 600;")
        self.save_btn.setEnabled(True)
        self.refresh_ui()

    def refresh_ui(self) -> None:
        if not self.current_save:
            return
        self.money_spin.setValue(max(0, self.current_save.money))
        stage = self.current_save.career_stage
        self.stage_combo.setCurrentIndex(stage if 0 <= stage <= 6 else 0)

        for i in range(GARAGE_SLOT_COUNT):
            s = self.current_save.get_slot_summary(i)
            car_hash = self.current_save.get_slot_car_hash(i)
            car_name = self.car_hash_index.get(car_hash, "Ocupado" if s.has_data else "Vazio")
            perf = "Perf OK" if s.performance_unlocked else "Perf parcial"
            self.slot_status_labels[i].setText(
                f"Slot {i + 1}: {car_name} | Uniques: {s.uniques_active}/9 | {perf}"
            )

        d = self.current_save.get_diagnostics()
        self.diag_size.setText(f"{d.file_size} bytes (Header total: {d.total_len})")
        self.diag_crc_a.setText(f"Salvo: 0x{d.stored_crc_a:08X} | Calc: 0x{d.calc_crc_a:08X}")
        self.diag_crc_b.setText(f"Salvo: 0x{d.stored_crc_b:08X} | Calc: 0x{d.calc_crc_b:08X}")
        self.diag_crc_h.setText(f"Salvo: 0x{d.stored_crc_h:08X} | Calc: 0x{d.calc_crc_h:08X}")

    def _ensure_loaded(self) -> bool:
        if not self.current_save:
            QMessageBox.warning(self, "Aviso", "Carregue um arquivo de save primeiro.")
            return False
        return True

    def apply_selected_unlocks(self) -> None:
        if not self._ensure_loaded():
            return
        assert self.current_save is not None
        cats: list[str] = []
        if self.chk_perf.isChecked():
            cats.append("performance")
        if self.chk_body.isChecked():
            cats.append("body")
        if self.chk_spec.isChecked():
            cats.append("specialties")
        if self.chk_gfx.isChecked():
            cats.append("graphics")

        for idx, cb in enumerate(self.slot_checks):
            if cb.isChecked():
                self.current_save.unlock_slot(idx, cats, unlock_uniques=self.chk_uniques.isChecked())

        self.refresh_ui()
        QMessageBox.information(self, "Pronto", "Desbloqueios aplicados em memória! Clique em 'Salvar Alterações'.")

    def apply_unlock_everything(self) -> None:
        if not self._ensure_loaded():
            return
        assert self.current_save is not None
        self.money_spin.setValue(999_999_999)
        self.stage_combo.setCurrentIndex(6)
        self.current_save.money = 999_999_999
        self.current_save.career_stage = 6
        all_cats = list(UNLOCK_RANGES.keys())
        for i in range(GARAGE_SLOT_COUNT):
            self.current_save.unlock_slot(i, all_cats, unlock_uniques=True)
        self.refresh_ui()
        QMessageBox.information(self, "Tudo Liberado", "Tudo configurado! Clique em 'Salvar Alterações' no topo.")

    def max_single_slot(self, slot_idx: int) -> None:
        if not self._ensure_loaded():
            return
        assert self.current_save is not None
        self.current_save.unlock_slot(slot_idx, list(UNLOCK_RANGES.keys()), unlock_uniques=True)
        self.refresh_ui()

    def export_slot(self, slot_idx: int) -> None:
        if not self._ensure_loaded():
            return
        assert self.current_save is not None
        path_str, _ = QFileDialog.getSaveFileName(
            self, f"Exportar Slot {slot_idx + 1}", f"nfsu2_slot_{slot_idx + 1}.bin", "Binário (*.bin)"
        )
        if path_str:
            self.current_save.export_slot_bin(slot_idx, Path(path_str))
            QMessageBox.information(self, "Exportado", f"Carro do Slot {slot_idx + 1} salvo em {path_str}.")

    def import_slot(self, slot_idx: int) -> None:
        if not self._ensure_loaded():
            return
        assert self.current_save is not None
        path_str, _ = QFileDialog.getOpenFileName(
            self, f"Importar Carro para Slot {slot_idx + 1}", "", "Binário (*.bin)"
        )
        if path_str:
            try:
                self.current_save.import_slot_bin(slot_idx, Path(path_str))
                self.refresh_ui()
                QMessageBox.information(self, "Importado", f"Carro importado para o Slot {slot_idx + 1}!")
            except Exception as exc:
                QMessageBox.critical(self, "Erro", str(exc))

    def recalculate_only(self) -> None:
        if not self._ensure_loaded():
            return
        assert self.current_save is not None
        self.current_save.recalculate_checksums()
        self.refresh_ui()

    def inject_selected_car(self) -> None:
        if not self._ensure_loaded():
            return
        assert self.current_save is not None
        car_name = self.donor_car_combo.currentText()
        if car_name not in self.car_donors:
            QMessageBox.warning(self, "Aviso", "Banco de carros não carregado.")
            return
        slot_idx = self.donor_slot_combo.currentIndex()
        self.current_save.apply_car_donor(slot_idx, self.car_donors[car_name])
        self.current_save.unlock_slot(slot_idx, list(UNLOCK_RANGES.keys()), unlock_uniques=True)
        self.refresh_ui()
        QMessageBox.information(
            self,
            "Carro Adicionado",
            f"'{car_name}' colocado no Slot {slot_idx + 1} com peças e uniques liberadas!\nClique em 'Salvar Alterações'.",
        )

    def apply_dyno_preset_to_slot(self) -> None:
        if not self._ensure_loaded():
            return
        assert self.current_save is not None
        slot_idx = self.dyno_slot_combo.currentIndex()
        profile_name = self.dyno_profile_combo.currentText()
        target_idx = self.dyno_target_combo.currentIndex()
        setup_indices = None if target_idx == 0 else [target_idx - 1]

        self.current_save.unlock_slot(slot_idx, ["performance"], unlock_uniques=True)
        self.current_save.apply_dyno_tune(slot_idx, profile_name, setup_indices=setup_indices)
        self.refresh_ui()
        QMessageBox.information(
            self,
            "Dinamômetro Aplicado",
            f"Tunagem '{profile_name}' aplicada no Slot {slot_idx + 1}!\nClique em 'Salvar Alterações'.",
        )

    def quick_apply_meta_car(self, car_name: str, dyno_profile: str) -> None:
        if not self._ensure_loaded():
            return
        assert self.current_save is not None
        if car_name not in self.car_donors:
            QMessageBox.warning(self, "Aviso", f"Carro '{car_name}' não encontrado no banco.")
            return
        slot_idx = self.dyno_slot_combo.currentIndex()
        self.current_save.apply_car_donor(slot_idx, self.car_donors[car_name])
        self.current_save.unlock_slot(slot_idx, list(UNLOCK_RANGES.keys()), unlock_uniques=True)
        self.current_save.apply_dyno_tune(slot_idx, dyno_profile)
        self.refresh_ui()
        QMessageBox.information(
            self,
            "Carro Meta Pronto!",
            f"'{car_name}' + '{dyno_profile}' + Todas as Peças/Uniques aplicados no Slot {slot_idx + 1}!\nClique em 'Salvar Alterações'.",
        )

    def open_web_search(self, query: str) -> None:
        url = f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"
        webbrowser.open(url)

    def save_changes(self) -> None:
        if not self._ensure_loaded() or not self.current_path:
            return
        assert self.current_save is not None
        self.current_save.money = self.money_spin.value()
        self.current_save.career_stage = self.stage_combo.currentIndex()
        backup_path = self.current_save.save_to_file(self.current_path, create_backup=True)
        self.refresh_ui()
        QMessageBox.information(
            self,
            "Save Atualizado!",
            f"Arquivo salvo com CRC-32 recalculado!\nBackup criado em:\n{backup_path}",
        )


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_QSS)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
