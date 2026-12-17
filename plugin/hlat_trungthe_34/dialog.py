import csv
from html import escape
import json
from pathlib import Path
import unicodedata
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import quote

from qgis.PyQt.QtCore import Qt, QUrl
from qgis.PyQt.QtGui import QColor, QDesktopServices, QFont, QIcon, QPainter
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame,
    QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMenu, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSpinBox, QSplitter, QTabWidget, QTableWidget, QToolButton,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)
from qgis.core import (
    Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsFeatureRequest,
    QgsMapLayerProxyModel, QgsProcessingAlgRunnerTask, QgsProcessingContext,
    QgsProcessingFeedback, QgsProject, QgsRectangle,
)
from qgis.gui import QgsFieldComboBox, QgsMapLayerComboBox, QgsProjectionSelectionWidget
from .maps import add_results, export_maps
from .ui import apply_dialog_style
from .core import BUFFER_SEGMENTS


class AreaChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.setMinimumHeight(255)

    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#ffffff"))
        p.setFont(QFont("Segoe UI", 9))
        if not self.rows:
            p.setPen(QColor("#617477")); p.drawText(self.rect(), Qt.AlignCenter, "Biểu đồ diện tích theo vùng sẽ xuất hiện sau khi chạy.")
            return
        max_area = max([float(row[2]) for row in self.rows] + [1])
        bar_height = min(29, (self.height() - 26) // len(self.rows))
        left, available = 135, max(20, self.width() - 235)
        for i, row in enumerate(self.rows):
            y = 10 + i * bar_height
            p.setPen(QColor("#183f47")); p.drawText(4, y + 15, str(row[0]))
            width = available * float(row[2]) / max_area
            p.setPen(Qt.NoPen); p.setBrush(QColor("#52758b")); p.drawRect(left, y + 2, int(width), 17)
            p.setPen(QColor("#183f47")); p.drawText(left + int(width) + 7, y + 15, "{:,.1f} m²".format(float(row[2])))


class HlatDialog(QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent or iface.mainWindow())
        self.iface = iface
        self.task = None
        self.outputs = None
        self.layers = {}
        self.web_servers = []
        self.setObjectName("hlatDialog")
        self.setWindowTitle("HLAT Trung thế")
        self._crs_manually_changed = False
        self.setWindowIcon(QIcon(str(Path(__file__).parent / "icon.svg")))
        self.setMinimumSize(780, 520)
        work = self.screen().availableGeometry()
        self.resize(min(940, work.width() - 40), min(720, work.height() - 56))
        self.setFont(QFont("Segoe UI", 10))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(9)

        header = QHBoxLayout()
        header.setSpacing(10)
        icon = QLabel()
        icon.setPixmap(self.windowIcon().pixmap(36, 36))
        icon.setFixedSize(40, 40)
        header.addWidget(icon)
        titles = QVBoxLayout()
        titles.setSpacing(3)
        title = QLabel("Giám sát HLAT lưới điện trung thế")
        title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        titles.addWidget(title)
        subtitle = QLabel("Nhà và khối nhà theo vùng quản lý điện lực")
        subtitle.setObjectName("dialogSubtitle")
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)
        outer.addLayout(header)

        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)
        self.build_input_page()
        self.build_result_page()

        self.log_toggle = QToolButton()
        self.log_toggle.setObjectName("logToggle")
        self.log_toggle.setText("Nhật ký xử lý")
        self.log_toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.log_toggle.setArrowType(Qt.RightArrow)
        self.log_toggle.setCheckable(True)
        self.log_toggle.toggled.connect(self.toggle_log)
        outer.addWidget(self.log_toggle, 0, Qt.AlignLeft)
        self.log = QTextEdit()
        self.log.setObjectName("processingLog")
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(65)
        self.log.setMaximumHeight(100)
        self.log.setPlaceholderText("Các bước xử lý và thông báo dữ liệu.")
        self.log.setVisible(False)
        outer.addWidget(self.log)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        self.status = QLabel("Chọn dữ liệu và tệp kết quả để bắt đầu.")
        self.status.setWordWrap(True)
        self.status.setMinimumWidth(0)
        footer.addWidget(self.status, 1)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(120)
        self.progress.setValue(0)
        footer.addWidget(self.progress)
        self.cancel_button = QPushButton("Hủy xử lý")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_run)
        footer.addWidget(self.cancel_button)
        self.run_button = QPushButton("Phân tích vi phạm")
        self.run_button.setObjectName("primary")
        self.run_button.clicked.connect(self.start_run)
        footer.addWidget(self.run_button)
        outer.addLayout(footer)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        apply_dialog_style(self)

    def build_input_page(self):
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("inputBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)
        source_row = QHBoxLayout()
        source_hint = QLabel("Thêm dữ liệu vào QGIS, sau đó chọn lớp đường dây, nhà và vùng quản lý.")
        source_hint.setWordWrap(True)
        source_hint.setObjectName("fieldHint")
        source_row.addWidget(source_hint, 1)
        self.add_data_button = QPushButton("Thêm lớp dữ liệu…")
        self.add_data_button.setIcon(QgsApplication.getThemeIcon("/mActionAddOgrLayer.svg"))
        self.add_data_button.clicked.connect(self.add_data)
        source_row.addWidget(self.add_data_button)
        layout.addLayout(source_row)

        data_group = QGroupBox("Dữ liệu đầu vào")
        data_group.setObjectName("inputGroup")
        data_form = QFormLayout(data_group)
        data_form.setVerticalSpacing(7)
        data_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.line_combo = self.layer_combo(QgsMapLayerProxyModel.LineLayer)
        self.house_combo = self.layer_combo(QgsMapLayerProxyModel.PolygonLayer)
        self.zone_combo = self.layer_combo(QgsMapLayerProxyModel.PolygonLayer)
        self.voltage_field = QgsFieldComboBox()
        self.zone_field = QgsFieldComboBox()
        self.line_combo.layerChanged.connect(self.line_changed)
        self.zone_combo.layerChanged.connect(self.zone_changed)
        data_form.addRow("Đường dây trung thế", self.line_combo)
        data_form.addRow("Trường cấp điện áp", self.voltage_field)
        data_form.addRow("Nhà và khối nhà", self.house_combo)
        data_form.addRow("Phân vùng quản lý điện lực", self.zone_combo)
        data_form.addRow("Trường tên vùng", self.zone_field)
        self.only_houses = QCheckBox("Chỉ lấy Nhà và Khối nhà khi lớp có trường phanLoai")
        self.only_houses.setChecked(False)
        self.only_houses.setToolTip("Mặc định xét toàn bộ polygon của lớp nhà, kể cả Cụm dân cư. Bật để chỉ lấy Nhà và Khối nhà. Nếu không có trường phanLoai, toàn bộ polygon được xét.")
        data_form.addRow("", self.only_houses)
        layout.addWidget(data_group)

        settings_group = QGroupBox("Khoảng cách hành lang")
        settings_group.setObjectName("inputGroup")
        settings_layout = QGridLayout(settings_group)
        settings_layout.setHorizontalSpacing(16)
        self.distances = []
        for i, (label, value) in enumerate((("35 kV", 4), ("22 kV", 3), ("Cấp còn lại", 2))):
            settings_layout.addWidget(QLabel(label), 0, i)
            spin = QDoubleSpinBox()
            spin.setRange(0.001, 10000)
            spin.setDecimals(3)
            spin.setValue(value)
            spin.setSuffix(" m")
            self.distances.append(spin)
            settings_layout.addWidget(spin, 1, i)
            settings_layout.setColumnStretch(i, 1)
        hint = QLabel("Khoảng cách mỗi phía đường dây, có thể điều chỉnh theo từng cấp điện áp.")
        hint.setObjectName("fieldHint")
        hint.setWordWrap(True)
        settings_layout.addWidget(hint, 2, 0, 1, 3)
        settings_layout.addWidget(QLabel("Số phân đoạn Buffer"), 3, 0)
        self.buffer_segments = QSpinBox()
        self.buffer_segments.setRange(1, 128)
        self.buffer_segments.setValue(BUFFER_SEGMENTS)
        self.buffer_segments.setToolTip("Số đoạn thẳng xấp xỉ mỗi 1/4 cung tròn ở đầu và góc đường dây. Mặc định 5, tương ứng tham số Segments của Buffer trong QGIS.")
        settings_layout.addWidget(self.buffer_segments, 3, 1)
        segment_hint = QLabel("Mỗi 1/4 cung tròn; mặc định 5.")
        segment_hint.setObjectName("fieldHint")
        segment_hint.setWordWrap(True)
        settings_layout.addWidget(segment_hint, 3, 2)
        layout.addWidget(settings_group)

        output_group = QGroupBox("Lưu kết quả")
        output_group.setObjectName("inputGroup")
        output_form = QFormLayout(output_group)
        output_form.setVerticalSpacing(8)
        output_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.crs = QgsProjectionSelectionWidget()
        project_crs = QgsProject.instance().crs()
        self.crs.setCrs(project_crs if self.metric_crs(project_crs) else QgsCoordinateReferenceSystem())
        self.crs.crsChanged.connect(self.crs_changed)
        output_form.addRow("Hệ tọa độ xử lý (mét)", self.crs)
        output_row = QHBoxLayout()
        output_row.setSpacing(8)
        self.output_path = QLineEdit()
        self.output_path.setPlaceholderText("Chọn thư mục và đặt tên tệp .gpkg mới…")
        self.output_path.setClearButtonEnabled(True)
        self.output_path.setToolTip("Đường dẫn GeoPackage mới. Hai bảng CSV và nhật ký được lưu cùng thư mục.")
        output_row.addWidget(self.output_path, 1)
        self.output_button = QPushButton("Chọn tệp…")
        self.output_button.setIcon(QgsApplication.getThemeIcon("/mActionFileOpen.svg"))
        self.output_button.clicked.connect(self.choose_output)
        output_row.addWidget(self.output_button)
        output_form.addRow("GeoPackage kết quả", output_row)
        hint = QLabel("Lưu cùng thư mục: danh mục nhà, thống kê diện tích và nhật ký CSV.")
        hint.setObjectName("fieldHint")
        hint.setWordWrap(True)
        output_form.addRow("", hint)
        crs_hint = QLabel("Dùng hệ tọa độ phẳng có đơn vị mét phù hợp với khu vực dữ liệu.")
        crs_hint.setObjectName("fieldHint")
        crs_hint.setWordWrap(True)
        output_form.addRow("", crs_hint)
        layout.addWidget(output_group)
        layout.addStretch()
        scroll.setWidget(body)
        self.tabs.addTab(scroll, "Dữ liệu và tham số")
        self.line_changed(self.line_combo.currentLayer())
        self.zone_changed(self.zone_combo.currentLayer())

    @staticmethod
    def metric_crs(crs):
        return crs.isValid() and not crs.isGeographic() and crs.mapUnits() == Qgis.DistanceUnit.Meters

    @staticmethod
    def suggest_field(combo, layer, candidates):
        combo.setLayer(layer)
        names = {name.casefold(): name for name in layer.fields().names()} if layer is not None else {}
        combo.setField(next((names[name.casefold()] for name in candidates if name.casefold() in names), ""))

    def line_changed(self, layer):
        self.suggest_field(self.voltage_field, layer, ("capDienAp", "voltage_kv", "dien_ap", "voltage", "kv"))
        if hasattr(self, "crs") and not self._crs_manually_changed and layer is not None:
            source_crs = layer.crs()
            project_crs = QgsProject.instance().crs()
            candidate = source_crs if self.metric_crs(source_crs) else project_crs if self.metric_crs(project_crs) else QgsCoordinateReferenceSystem()
            blocked = self.crs.blockSignals(True)
            self.crs.setCrs(candidate)
            self.crs.blockSignals(blocked)

    def zone_changed(self, layer):
        self.suggest_field(self.zone_field, layer, ("TenKVQLDL", "zone_name", "ten_vung", "vung_ql", "region_name", "name"))

    def crs_changed(self, crs):
        self._crs_manually_changed = True

    def toggle_log(self, visible):
        self.log.setVisible(visible)
        self.log_toggle.setArrowType(Qt.DownArrow if visible else Qt.RightArrow)

    def layer_combo(self, filter_type):
        combo = QgsMapLayerComboBox(); combo.setFilters(filter_type); combo.setAllowEmptyLayer(True)
        combo.setCurrentIndex(0)
        return combo

    def build_result_page(self):
        page = QWidget(); layout = QVBoxLayout(page); layout.setContentsMargins(0, 12, 0, 0)
        self.metrics_label = QLabel("Chưa có kết quả. Nạp dữ liệu và chạy phân tích để xem thống kê.")
        self.metrics_label.setWordWrap(True)
        self.metrics_label.setObjectName("resultSummary")
        layout.addWidget(self.metrics_label)
        self.summary_table = QTableWidget(0, 4)
        self.summary_table.setHorizontalHeaderLabels(["Vùng quản lý", "Số nhà", "Diện tích (m²)", "Diện tích (ha)"])
        self.summary_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.summary_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.summary_table.verticalHeader().setDefaultSectionSize(30)
        self.summary_table.verticalHeader().hide()
        self.summary_table.setAlternatingRowColors(True)
        self.summary_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.summary_table.setMinimumWidth(380)
        self.summary_table.setMinimumHeight(240); self.summary_table.setEditTriggers(QTableWidget.NoEditTriggers)
        panels = QSplitter(Qt.Horizontal)
        panels.addWidget(self.summary_table)
        self.chart = AreaChart()
        self.chart.setMinimumHeight(240)
        self.chart.setMinimumWidth(300)
        panels.addWidget(self.chart)
        panels.setStretchFactor(0, 3)
        panels.setStretchFactor(1, 2)
        panels.setSizes([480, 360])
        panels.setChildrenCollapsible(False)
        layout.addWidget(panels, 1)
        note = QLabel("Số nhà theo vùng tính riêng từng vùng; một nhà qua ranh giới có thể thuộc nhiều vùng.")
        note.setWordWrap(True); layout.addWidget(note)
        row = QHBoxLayout()
        self.catalog_button = QPushButton("Danh mục nhà và xem bản đồ"); self.catalog_button.clicked.connect(self.show_catalog)
        self.pdf_button = QPushButton("Xuất bản đồ PDF…"); self.pdf_button.clicked.connect(self.export_pdf)
        self.web_button = QPushButton("Xuất bản đồ web…")
        web_menu = QMenu(self.web_button)
        self.web_hlat_action = web_menu.addAction("Web HLAT (tra cứu, so sánh A/B)…", self.export_web)
        self.qgis2web_action = web_menu.addAction("Xuất qua QGIS2Web…", self.export_qgis2web)
        web_menu.addSeparator()
        web_menu.addAction("Mở lại bản đồ web…", self.open_saved_web)
        self.web_hlat_action.setEnabled(False)
        self.qgis2web_action.setEnabled(False)
        self.web_button.setMenu(web_menu)
        self.folder_button = QPushButton("Mở thư mục kết quả"); self.folder_button.clicked.connect(self.open_output_folder)
        for button in (self.catalog_button, self.pdf_button, self.web_button, self.folder_button):
            button.setEnabled(False); row.addWidget(button)
        self.web_button.setEnabled(True)
        row.addStretch(); layout.addLayout(row); self.tabs.addTab(page, "Kết quả và thống kê")

    def add_data(self):
        self.iface.openDataSourceManagerPage("ogr")

    def choose_output(self):
        path, _ = QFileDialog.getSaveFileName(self, "Lưu kết quả lần chạy", str(Path.home() / "Documents" / "hlat_trung_the.gpkg"), "GeoPackage (*.gpkg)")
        if path:
            self.output_path.setText(path if path.lower().endswith(".gpkg") else path + ".gpkg")

    def start_run(self):
        if self.task:
            return
        source_layers = [combo.currentLayer() for combo in (self.line_combo, self.house_combo, self.zone_combo)]
        if any(layer is None or not layer.isValid() for layer in source_layers):
            QMessageBox.warning(self, "Thiếu dữ liệu", "Chọn đủ đường dây, nhà và phân vùng quản lý."); return
        if not self.voltage_field.currentField() or not self.zone_field.currentField():
            QMessageBox.warning(self, "Thiếu trường dữ liệu", "Chọn trường cấp điện áp của đường dây và trường tên vùng quản lý."); return
        if not self.metric_crs(self.crs.crs()):
            QMessageBox.warning(self, "Chọn hệ tọa độ đo", "Chọn hệ tọa độ phẳng có đơn vị mét phù hợp khu vực dữ liệu."); return
        if not self.output_path.text().strip():
            QMessageBox.warning(self, "Thiếu nơi lưu", "Chọn tệp GeoPackage kết quả."); return
        self.context = QgsProcessingContext(); self.context.setProject(QgsProject.instance())
        self.feedback = QgsProcessingFeedback()
        self.feedback.progressChanged.connect(lambda value: self.progress.setValue(int(value)))
        self.feedback.progressChanged.connect(lambda _: self.read_feedback())
        self.log.clear(); self.logged_lines = 0
        params = dict(zip(("LINES", "HOUSES", "ZONES"), source_layers))
        self.analyzed_line_layer = source_layers[0]
        self.analyzed_sources = [layer.clone() for layer in source_layers]
        params.update(VOLTAGE_FIELD=self.voltage_field.currentField(), ZONE_FIELD=self.zone_field.currentField(),
                      ONLY_HOUSES=self.only_houses.isChecked(), BUFFER_SEGMENTS=self.buffer_segments.value(),
                      CRS=self.crs.crs(), OUTPUT=self.output_path.text().strip())
        params.update(zip(("D35", "D22", "DOTHER"), [s.value() for s in self.distances]))
        algorithm = QgsApplication.processingRegistry().algorithmById("hlat34:phan_tich_vi_pham")
        self.task = QgsProcessingAlgRunnerTask(algorithm, params, self.context, self.feedback)
        self.task.setDependentLayers(source_layers)
        self.task.executed.connect(self.finished)
        self.set_running(True)
        QgsApplication.taskManager().addTask(self.task)

    def read_feedback(self):
        text = self.feedback.textLog()
        self.log.setPlainText(text)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def set_running(self, running):
        for widget in (self.run_button, self.add_data_button, self.output_button, self.output_path, self.line_combo,
                       self.house_combo, self.zone_combo, self.voltage_field, self.zone_field, self.crs, self.only_houses,
                       self.buffer_segments, *self.distances):
            widget.setEnabled(not running)
        for widget in (self.catalog_button, self.pdf_button, self.folder_button, self.web_hlat_action, self.qgis2web_action):
            widget.setEnabled(not running and self.outputs is not None)
        self.web_button.setEnabled(not running)
        self.cancel_button.setEnabled(running)
        self.status.setText("Đang xử lý…" if running else "Sẵn sàng")

    def cancel_run(self):
        if self.task:
            self.feedback.cancel(); self.task.cancel(); self.status.setText("Đang hủy xử lý…")

    def finished(self, successful, results):
        self.read_feedback()
        canceled = self.feedback.isCanceled()
        self.task = None; self.set_running(False)
        if not successful:
            self.status.setText("Đã hủy" if canceled else "Phân tích chưa hoàn tất • xem nhật ký")
            self.log_toggle.setChecked(True)
            return
        try:
            self.load_result(results)
        except Exception as error:
            self.log.append(str(error)); self.status.setText("Đã lưu kết quả; lỗi hiển thị")
            self.log_toggle.setChecked(True)

    def load_result(self, outputs):
        self.outputs = outputs
        self.layers = add_results(self.iface, outputs["OUTPUT"])
        self.info = json.loads(Path(outputs["INFO"]).read_text(encoding="utf-8"))
        metrics = self.info["metrics"]
        self.metrics_label.setText("{:,.0f} nhà / khối nhà     •     {:,.2f} m² trong hành lang     •     {} vùng quản lý".format(
            metrics["violation_houses"], metrics["violation_area_m2"], metrics["zone_count"]))
        with Path(outputs["SUMMARY"]).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream))[1:]
        self.summary_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                value = "{:,.2f}".format(float(value)) if j >= 2 else value
                item = QTableWidgetItem(value)
                if j: item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.summary_table.setItem(i, j, item)
        self.chart.rows = rows; self.chart.update()
        for widget in (self.catalog_button, self.pdf_button, self.web_button, self.folder_button,
                       self.web_hlat_action, self.qgis2web_action):
            widget.setEnabled(True)
        self.tabs.setCurrentIndex(1); self.status.setText("Hoàn tất • đã lưu GeoPackage, hai bảng CSV và nhật ký")
        self.progress.setValue(100)

    def show_catalog(self):
        if not self.outputs:
            return
        dialog = QDialog(self); dialog.setWindowTitle("Danh mục nhà vi phạm • nhấp đúp để xem trên bản đồ"); dialog.resize(970, 580)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Mỗi dòng là một nhà trong một vùng quản lý. FID nguồn là khóa đối chiếu."))
        search_row = QHBoxLayout()
        search = QLineEdit(); search.setObjectName("catalog_search")
        search.setPlaceholderText("Tìm theo FID, mã nhận dạng hoặc tên vùng…")
        search.setClearButtonEnabled(True)
        search.setAccessibleName("Tìm trong danh mục nhà vi phạm")
        search_label = QLabel("Tìm kiếm"); search_label.setBuddy(search)
        zone = QComboBox(); zone.setObjectName("catalog_zone")
        zone.setAccessibleName("Lọc vùng quản lý"); zone.addItem("Tất cả vùng quản lý", None)
        zone.setMinimumWidth(190)
        search_row.addWidget(search_label); search_row.addWidget(search, 1); search_row.addWidget(zone)
        layout.addLayout(search_row)
        table = QTableWidget(); table.setObjectName("catalog_table"); layout.addWidget(table)
        with Path(self.outputs["CATALOG"]).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream))[1:]
        table.setColumnCount(5); table.setHorizontalHeaderLabels(["FID nguồn", "Mã nhận dạng", "Vùng quản lý", "Diện tích nhà (m²)", "Trong HLAT (m²)"])
        table.setRowCount(len(rows)); table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectRows); table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for name in sorted({row[2] for row in rows}, key=str.casefold):
            zone.addItem(name, name)
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                table.setItem(i, j, QTableWidgetItem("{:,.2f}".format(float(value)) if j >= 3 else value))
        empty = QLabel("Không tìm thấy nhà phù hợp. Thử từ khóa khác hoặc chọn Tất cả vùng quản lý.")
        empty.setObjectName("catalog_empty"); empty.setWordWrap(True); layout.addWidget(empty)
        count = QLabel(); count.setObjectName("catalog_count"); layout.addWidget(count)

        def search_key(value):
            value = unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
            return "".join(char for char in value if not unicodedata.combining(char))

        haystacks = [search_key(" ".join(row[:3])) for row in rows]

        def filter_rows():
            words = search_key(search.text()).split()
            selected_zone = zone.currentData()
            visible = 0; houses = set()
            table.setUpdatesEnabled(False)
            try:
                for i, row in enumerate(rows):
                    matches = (selected_zone is None or row[2] == selected_zone) and all(word in haystacks[i] for word in words)
                    table.setRowHidden(i, not matches)
                    if matches:
                        visible += 1; houses.add(row[0])
                if table.currentRow() >= 0 and table.isRowHidden(table.currentRow()):
                    table.clearSelection(); table.setCurrentCell(-1, -1)
            finally:
                table.setUpdatesEnabled(True)
            table.scrollToTop()
            empty.setVisible(not visible)
            count.setText("Hiển thị {:,} / {:,} dòng · {:,} nhà / khối nhà".format(visible, len(rows), len(houses)))

        search.textChanged.connect(filter_rows); zone.currentIndexChanged.connect(filter_rows)
        filter_rows()
        def zoom(row, col):
            fid = int(table.item(row, 0).text()); layer = self.layers["nha_vi_pham"]
            features = list(layer.getFeatures(QgsFeatureRequest().setFilterExpression('"source_fid" = %d' % fid)))
            if features:
                layer.selectByIds([features[0].id()])
                extent = QgsRectangle(features[0].geometry().boundingBox()); extent.grow(50)
                self.iface.mapCanvas().setExtent(extent); self.iface.mapCanvas().refresh()
                dialog.hide(); self.hide()
        table.cellDoubleClicked.connect(zoom)
        dialog.setAttribute(Qt.WA_DeleteOnClose); dialog.show()
        search.setFocus()

    def export_pdf(self):
        if not self.outputs:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Xuất bản đồ tổng quan và chi tiết", str(Path(self.outputs["OUTPUT"]).with_suffix(".pdf")), "PDF (*.pdf)")
        if not path: return
        try:
            metrics = dict(self.info["metrics"], distances_m=self.info["parameters"]["distances_m"])
            export_maps(QgsProject.instance(), self.layers, metrics, path, getattr(self, "analyzed_sources", None))
            self.log.append("Đã xuất bản đồ PDF: " + path)
        except Exception as error:
            QMessageBox.warning(self, "Lỗi xuất bản đồ", str(error))

    def open_output_folder(self):
        if self.outputs:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.outputs["OUTPUT"]).parent)))

    def export_qgis2web(self):
        if not self.outputs:
            return
        from .qgis2web_bridge import Qgis2WebNotInstalled, open_qgis2web
        try:
            open_qgis2web(self.layers)
            self.log.append("Đã mở QGIS2Web với mẫu hlat34-interactive. Chọn Local Export để lưu; sau đó dùng Xuất bản đồ web → Mở lại bản đồ web… để mở index.html qua HTTP và tải nền OpenStreetMap.")
            self.hide()
        except Qgis2WebNotInstalled as error:
            QMessageBox.information(self, "Cài QGIS2Web", str(error))
            self.iface.pluginManagerInterface().showPluginManager(0)
        except Exception as error:
            QMessageBox.warning(self, "Không mở được QGIS2Web", str(error))

    def export_web(self):
        if not self.outputs:
            return
        directory = QFileDialog.getExistingDirectory(self, "Chọn thư mục chứa bản đồ web", str(Path(self.outputs["OUTPUT"]).parent))
        if not directory:
            return
        from .web_export import export_web
        target = Path(directory) / (Path(self.outputs["OUTPUT"]).stem + "_web_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
        try:
            line = getattr(self, "analyzed_line_layer", self.line_combo.currentLayer())
            if line is not None:
                try: line.isValid()
                except RuntimeError: line = None
            sources = getattr(self, 'analyzed_sources', [line, self.house_combo.currentLayer(), self.zone_combo.currentLayer()])
            index = export_web(self.outputs["OUTPUT"], target, *sources)
            self.open_web_index(index)
            self.log.append("Đã xuất bản đồ web: " + str(index) + ". Giữ QGIS mở để xem máy chủ cục bộ; dùng MoBanDoWeb.bat để mở lại.")
        except Exception as error:
            QMessageBox.warning(self, "Lỗi xuất bản đồ web", str(error))

    def open_web_index(self, index):
        index = Path(index).resolve()
        if not index.is_file():
            raise RuntimeError("Không tìm thấy tệp bản đồ HTML: " + str(index))
        directory = str(index.parent)
        server = next((s for s in self.web_servers if getattr(s, "hlat_directory", None) == directory
                       and s.fileno() != -1), None)
        if server is None:
            class WebHandler(SimpleHTTPRequestHandler):
                def end_headers(self):
                    self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
                    super().end_headers()
            server = ThreadingHTTPServer(("127.0.0.1", 0), partial(WebHandler, directory=directory))
            server.daemon_threads = True
            server.hlat_directory = directory
            Thread(target=server.serve_forever, daemon=True).start()
            self.web_servers.append(server)
        url = "http://127.0.0.1:%d/%s" % (server.server_port, quote(index.name))
        QDesktopServices.openUrl(QUrl(url))
        self.log.append("Đã mở bản đồ web: " + url + ". Giữ QGIS mở để dùng máy chủ cục bộ.")
        return url

    def open_saved_web(self):
        directory = str(Path(self.outputs["OUTPUT"]).parent) if self.outputs else ""
        path, _ = QFileDialog.getOpenFileName(self, "Chọn index.html của bản đồ đã xuất", directory, "Bản đồ HTML (*.html *.htm)")
        if not path:
            return
        try:
            self.open_web_index(path)
        except Exception as error:
            QMessageBox.warning(self, "Không mở được bản đồ web", str(error))

    def closeEvent(self, event):
        # Giữ đối tượng dialog/context sống trong khi worker đang chạy.
        if self.task:
            self.hide(); event.ignore()
        else:
            event.accept()
