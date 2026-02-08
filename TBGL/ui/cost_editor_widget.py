"""
工程造价编辑器主界面
整合版本管理、费率设置、树形编辑等功能
"""
from typing import Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QDoubleSpinBox, QFrame, QSplitter, QMessageBox,
    QGroupBox, QGridLayout, QLineEdit, QTabWidget
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from .cost_tree_widget import CostTreeWidget, ResourceEditDialog
from ..data.cost_database import CostDatabase
from ..data.cost_models import BiddingVersion, PriceMode


class RateSettingWidget(QGroupBox):
    """费率设置组件"""

    rates_changed = Signal()  # 费率变更信号

    def __init__(self, cost_db: CostDatabase, parent=None):
        super().__init__("费率设置", parent)
        self.cost_db = cost_db
        self.version_id: Optional[int] = None
        self._setup_ui()

    def _setup_ui(self):
        """设置UI"""
        layout = QGridLayout(self)

        # 利润费率
        layout.addWidget(QLabel("利润费率:"), 0, 0)
        self.profit_rate_spin = QDoubleSpinBox()
        self.profit_rate_spin.setRange(0, 100)
        self.profit_rate_spin.setDecimals(2)
        self.profit_rate_spin.setSuffix("%")
        self.profit_rate_spin.valueChanged.connect(self._on_rate_changed)
        layout.addWidget(self.profit_rate_spin, 0, 1)

        # 管理费费率
        layout.addWidget(QLabel("管理费费率:"), 1, 0)
        self.management_rate_spin = QDoubleSpinBox()
        self.management_rate_spin.setRange(0, 100)
        self.management_rate_spin.setDecimals(2)
        self.management_rate_spin.setSuffix("%")
        self.management_rate_spin.valueChanged.connect(self._on_rate_changed)
        layout.addWidget(self.management_rate_spin, 1, 1)

        # 税金费率
        layout.addWidget(QLabel("税金费率:"), 2, 0)
        self.tax_rate_spin = QDoubleSpinBox()
        self.tax_rate_spin.setRange(0, 100)
        self.tax_rate_spin.setDecimals(2)
        self.tax_rate_spin.setSuffix("%")
        self.tax_rate_spin.valueChanged.connect(self._on_rate_changed)
        layout.addWidget(self.tax_rate_spin, 2, 1)

        # 应用按钮
        self.apply_btn = QPushButton("应用费率")
        self.apply_btn.setStyleSheet("""
            QPushButton {
                background-color: #1890ff;
                color: white;
                border: none;
                padding: 5px 15px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #40a9ff;
            }
        """)
        self.apply_btn.clicked.connect(self._apply_rates)
        layout.addWidget(self.apply_btn, 3, 0, 1, 2)

        # 单价模式
        layout.addWidget(QLabel("单价模式:"), 4, 0)
        self.price_mode_combo = QComboBox()
        self.price_mode_combo.addItem("全费用单价", "full_cost")
        self.price_mode_combo.addItem("标准单价", "standard")
        self.price_mode_combo.currentIndexChanged.connect(self._on_price_mode_changed)
        layout.addWidget(self.price_mode_combo, 4, 1)

    def set_version(self, version_id: int):
        """设置当前版本"""
        self.version_id = version_id

        # 从数据库加载费率
        result = self.cost_db.db.execute_query(
            "SELECT profit_rate, management_rate, tax_rate, price_mode "
            "FROM bidding_versions WHERE id = %s",
            (version_id,)
        )

        if result:
            row = result[0]
            self.profit_rate_spin.setValue(float(row['profit_rate'] or 0))
            self.management_rate_spin.setValue(float(row['management_rate'] or 0))
            self.tax_rate_spin.setValue(float(row['tax_rate'] or 0))

            # 设置单价模式
            price_mode = row.get('price_mode', 'full_cost')
            index = 0 if price_mode == 'full_cost' else 1
            self.price_mode_combo.setCurrentIndex(index)

    def _on_rate_changed(self):
        """费率输入变化"""
        # 只是记录，不立即应用
        pass

    def _apply_rates(self):
        """应用费率到当前版本"""
        if not self.version_id:
            QMessageBox.warning(self, "警告", "请先选择版本")
            return

        # 确认对话框
        reply = QMessageBox.question(
            self, "确认应用",
            "应用新费率将重新计算所有清单项，是否继续？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            # 更新数据库
            self.cost_db.update_version_rates(
                self.version_id,
                self.profit_rate_spin.value(),
                self.management_rate_spin.value(),
                self.tax_rate_spin.value()
            )

            self.rates_changed.emit()
            QMessageBox.information(self, "完成", "费率已应用")

    def _on_price_mode_changed(self, index):
        """单价模式变更"""
        if not self.version_id:
            return

        price_mode = self.price_mode_combo.currentData()

        # 更新数据库
        self.cost_db.db.execute_update(
            "UPDATE bidding_versions SET price_mode = %s WHERE id = %s",
            (price_mode, self.version_id)
        )

        # 触发重新计算
        self.cost_db.db.execute_update(
            "UPDATE cost_items SET updated_at = NOW() "
            "WHERE version_id = %s AND item_type = 'bill_item'",
            (self.version_id,)
        )

        self.rates_changed.emit()


class VersionManagerWidget(QGroupBox):
    """版本管理组件"""

    version_changed = Signal(int)  # 版本切换信号，参数为版本ID

    def __init__(self, cost_db: CostDatabase, bidding_id: int, parent=None):
        super().__init__("版本管理", parent)
        self.cost_db = cost_db
        self.bidding_id = bidding_id
        self._setup_ui()
        self._load_versions()

    def _setup_ui(self):
        """设置UI"""
        layout = QHBoxLayout(self)

        # 版本选择
        layout.addWidget(QLabel("当前版本:"))
        self.version_combo = QComboBox()
        self.version_combo.setMinimumWidth(150)
        self.version_combo.currentIndexChanged.connect(self._on_version_changed)
        layout.addWidget(self.version_combo)

        # 新建版本按钮
        self.new_version_btn = QPushButton("新建版本")
        self.new_version_btn.clicked.connect(self._create_new_version)
        layout.addWidget(self.new_version_btn)

        # 复制版本按钮
        self.copy_version_btn = QPushButton("复制当前版本")
        self.copy_version_btn.clicked.connect(self._copy_current_version)
        layout.addWidget(self.copy_version_btn)

        layout.addStretch()

    def _load_versions(self):
        """加载版本列表"""
        self.version_combo.clear()

        versions = self.cost_db.db.execute_query(
            "SELECT id, version_code, version_name, is_active "
            "FROM bidding_versions WHERE bidding_id = %s "
            "ORDER BY created_at DESC",
            (self.bidding_id,)
        )

        for ver in versions:
            display_text = f"{ver['version_code']} - {ver['version_name']}"
            if ver['is_active']:
                display_text += " (当前)"
            self.version_combo.addItem(display_text, ver['id'])

    def _on_version_changed(self, index):
        """版本切换"""
        version_id = self.version_combo.currentData()
        if version_id:
            # 设置为当前生效版本
            self.cost_db.db.execute_update(
                "UPDATE bidding_versions SET is_active = FALSE WHERE bidding_id = %s",
                (self.bidding_id,)
            )
            self.cost_db.db.execute_update(
                "UPDATE bidding_versions SET is_active = TRUE WHERE id = %s",
                (version_id,)
            )

            self.version_changed.emit(version_id)

    def _create_new_version(self):
        """创建新版本"""
        from PySide6.QtWidgets import QInputDialog

        version_name, ok = QInputDialog.getText(
            self, "新建版本", "请输入版本名称:"
        )

        if ok and version_name:
            # 生成版本号
            result = self.cost_db.db.execute_query(
                "SELECT COUNT(*) as count FROM bidding_versions WHERE bidding_id = %s",
                (self.bidding_id,)
            )
            count = result[0]['count'] if result else 0
            version_code = f"V{count + 1}.0"

            # 创建版本
            new_id = self.cost_db.create_version(
                bidding_id=self.bidding_id,
                version_code=version_code,
                version_name=version_name
            )

            if new_id:
                self._load_versions()
                # 选中新版本
                index = self.version_combo.findData(new_id)
                if index >= 0:
                    self.version_combo.setCurrentIndex(index)

    def _copy_current_version(self):
        """复制当前版本"""
        current_id = self.version_combo.currentData()
        if not current_id:
            QMessageBox.warning(self, "警告", "请先选择一个版本")
            return

        from PySide6.QtWidgets import QInputDialog

        version_name, ok = QInputDialog.getText(
            self, "复制版本", "请输入新版本名称:"
        )

        if ok and version_name:
            # 获取当前版本信息
            version_info = self.cost_db.db.execute_query(
                "SELECT * FROM bidding_versions WHERE id = %s",
                (current_id,)
            )

            if not version_info:
                return

            ver = version_info[0]

            # 生成新版本号
            result = self.cost_db.db.execute_query(
                "SELECT COUNT(*) as count FROM bidding_versions WHERE bidding_id = %s",
                (self.bidding_id,)
            )
            count = result[0]['count'] if result else 0
            version_code = f"V{count + 1}.0"

            # 创建新版本
            new_id = self.cost_db.create_version(
                bidding_id=self.bidding_id,
                version_code=version_code,
                version_name=version_name,
                profit_rate=ver['profit_rate'],
                management_rate=ver['management_rate'],
                tax_rate=ver['tax_rate'],
                price_mode=ver['price_mode']
            )

            if new_id:
                # 复制所有项目数据
                self._copy_version_data(current_id, new_id)

                self._load_versions()
                index = self.version_combo.findData(new_id)
                if index >= 0:
                    self.version_combo.setCurrentIndex(index)

    def _copy_version_data(self, source_version_id: int, target_version_id: int):
        """复制版本数据"""
        # 获取源版本的所有项目
        items = self.cost_db.get_version_items(source_version_id)

        # ID映射表（旧ID -> 新ID）
        id_map = {None: None}

        # 按层级排序，确保父节点先创建
        items.sort(key=lambda x: x['level'])

        for item in items:
            old_id = item['id']
            parent_id = id_map.get(item['parent_id'])

            # 创建新项目
            new_id = self.cost_db.create_cost_item(
                version_id=target_version_id,
                item_type=item['item_type'],
                name=item['name'],
                parent_id=parent_id,
                sequence=item['sequence'],
                code=item['code'],
                specification=item['specification'],
                description=item['description'],
                unit=item['unit'],
                quantity=item['quantity'],
                sort_order=item['sort_order']
            )

            id_map[old_id] = new_id

            # 如果是定额项目，复制资源明细
            if item['item_type'] == 'quota_item':
                resources = self.cost_db.get_resource_items(old_id)
                for res in resources:
                    self.cost_db.create_resource_item(
                        cost_item_id=new_id,
                        resource_type=res['resource_type'],
                        resource_name=res['resource_name'],
                        resource_code=res['resource_code'],
                        specification=res['specification'],
                        unit=res['unit'],
                        consumption=res['consumption'],
                        loss_rate=res['loss_rate'],
                        unit_price=res['unit_price'],
                        sort_order=res['sort_order']
                    )

    def get_current_version_id(self) -> Optional[int]:
        """获取当前版本ID"""
        return self.version_combo.currentData()


class TotalsDisplayWidget(QGroupBox):
    """汇总数据显示组件"""

    def __init__(self, parent=None):
        super().__init__("造价汇总", parent)
        self._setup_ui()

    def _setup_ui(self):
        """设置UI"""
        layout = QGridLayout(self)

        # 直接费
        layout.addWidget(QLabel("人工费合计:"), 0, 0)
        self.labor_label = QLabel("¥ 0.00")
        self.labor_label.setStyleSheet("font-weight: bold; color: #1890ff;")
        layout.addWidget(self.labor_label, 0, 1)

        layout.addWidget(QLabel("主材费合计:"), 1, 0)
        self.main_material_label = QLabel("¥ 0.00")
        self.main_material_label.setStyleSheet("font-weight: bold; color: #1890ff;")
        layout.addWidget(self.main_material_label, 1, 1)

        layout.addWidget(QLabel("辅材费合计:"), 2, 0)
        self.aux_material_label = QLabel("¥ 0.00")
        layout.addWidget(self.aux_material_label, 2, 1)

        layout.addWidget(QLabel("机械费合计:"), 0, 2)
        self.machinery_label = QLabel("¥ 0.00")
        layout.addWidget(self.machinery_label, 0, 3)

        layout.addWidget(QLabel("其他费合计:"), 1, 2)
        self.other_label = QLabel("¥ 0.00")
        layout.addWidget(self.other_label, 1, 3)

        # 费用
        layout.addWidget(QLabel("利润:"), 3, 0)
        self.profit_label = QLabel("¥ 0.00")
        self.profit_label.setStyleSheet("color: #52c41a;")
        layout.addWidget(self.profit_label, 3, 1)

        layout.addWidget(QLabel("管理费:"), 4, 0)
        self.management_label = QLabel("¥ 0.00")
        self.management_label.setStyleSheet("color: #52c41a;")
        layout.addWidget(self.management_label, 4, 1)

        layout.addWidget(QLabel("税金:"), 3, 2)
        self.tax_label = QLabel("¥ 0.00")
        self.tax_label.setStyleSheet("color: #52c41a;")
        layout.addWidget(self.tax_label, 3, 3)

        # 总造价
        layout.addWidget(QLabel("总造价:"), 5, 0)
        self.total_label = QLabel("¥ 0.00")
        self.total_label.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
            color: #f5222d;
        """)
        layout.addWidget(self.total_label, 5, 1, 1, 3)

    def update_totals(self, totals: dict):
        """更新汇总数据"""
        self.labor_label.setText(f"¥ {float(totals.get('total_labor') or 0):,.2f}")
        self.main_material_label.setText(f"¥ {float(totals.get('total_main_material') or 0):,.2f}")
        self.aux_material_label.setText(f"¥ {float(totals.get('total_aux_material') or 0):,.2f}")
        self.machinery_label.setText(f"¥ {float(totals.get('total_machinery') or 0):,.2f}")
        self.other_label.setText(f"¥ {float(totals.get('total_other') or 0):,.2f}")
        self.profit_label.setText(f"¥ {float(totals.get('total_profit') or 0):,.2f}")
        self.management_label.setText(f"¥ {float(totals.get('total_management') or 0):,.2f}")
        self.tax_label.setText(f"¥ {float(totals.get('total_tax') or 0):,.2f}")
        self.total_label.setText(f"¥ {float(totals.get('total_comprehensive') or 0):,.2f}")


class CostEditorWidget(QWidget):
    """工程造价编辑器主界面"""

    def __init__(self, cost_db: CostDatabase, bidding_id: int, parent=None):
        super().__init__(parent)
        self.cost_db = cost_db
        self.bidding_id = bidding_id
        self._setup_ui()

    def _setup_ui(self):
        """设置UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)

        # 顶部工具栏
        toolbar = QFrame()
        toolbar.setStyleSheet("background-color: #f5f5f5; border-radius: 4px;")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(10, 5, 10, 5)

        # 版本管理
        self.version_manager = VersionManagerWidget(
            self.cost_db, self.bidding_id, self
        )
        self.version_manager.version_changed.connect(self._on_version_changed)
        toolbar_layout.addWidget(self.version_manager)

        toolbar_layout.addStretch()

        main_layout.addWidget(toolbar)

        # 中间分割器
        splitter = QSplitter(Qt.Horizontal)

        # 左侧控制面板
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # 费率设置
        self.rate_widget = RateSettingWidget(self.cost_db, self)
        self.rate_widget.rates_changed.connect(self._on_rates_changed)
        left_layout.addWidget(self.rate_widget)

        # 汇总显示
        self.totals_widget = TotalsDisplayWidget(self)
        left_layout.addWidget(self.totals_widget)

        left_layout.addStretch()

        splitter.addWidget(left_panel)

        # 右侧树形编辑器
        self.tree_widget = CostTreeWidget(self.cost_db, self)
        self.tree_widget.totals_updated.connect(self.totals_widget.update_totals)
        splitter.addWidget(self.tree_widget)

        # 设置分割比例
        splitter.setSizes([300, 900])

        main_layout.addWidget(splitter)

        # 初始化加载
        self._initialize()

    def _initialize(self):
        """初始化加载"""
        # 获取当前生效的版本
        result = self.cost_db.db.execute_query(
            "SELECT id FROM bidding_versions WHERE bidding_id = %s AND is_active = TRUE",
            (self.bidding_id,)
        )

        if result:
            version_id = result[0]['id']
            self._load_version(version_id)
        else:
            # 没有版本，创建初始版本
            version_id = self.cost_db.create_version(
                bidding_id=self.bidding_id,
                version_code="V1.0",
                version_name="初始版本"
            )
            self._load_version(version_id)

    def _load_version(self, version_id: int):
        """加载版本"""
        # 更新版本管理器
        index = self.version_manager.version_combo.findData(version_id)
        if index >= 0:
            self.version_manager.version_combo.setCurrentIndex(index)

        # 更新费率设置
        self.rate_widget.set_version(version_id)

        # 加载树形数据
        self.tree_widget.load_version(version_id)

    def _on_version_changed(self, version_id: int):
        """版本切换"""
        self._load_version(version_id)

    def _on_rates_changed(self):
        """费率变更"""
        # 刷新树形数据
        if self.tree_widget.version_id:
            self.tree_widget.load_version(self.tree_widget.version_id)

    def refresh(self):
        """刷新显示"""
        if self.tree_widget.version_id:
            self.tree_widget.load_version(self.tree_widget.version_id)
