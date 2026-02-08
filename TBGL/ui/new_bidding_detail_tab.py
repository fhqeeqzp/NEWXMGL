"""
新的投标明细页签
基于原有UI布局，使用新的数据库计算模式
支持层级结构：单位工程 → 单项工程 → 分部工程 → 清单项 → 定额项目
"""
import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTextEdit, QTreeWidget, QTreeWidgetItem, QHeaderView,
    QAbstractItemView, QMenu, QDialog, QCheckBox, QScrollArea,
    QGridLayout, QFrame, QApplication, QFileDialog, QDoubleSpinBox,
    QPushButton, QComboBox, QMessageBox, QInputDialog
)
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QAction, QColor
from typing import Optional, Dict, List

from ui.message_dialog import MessageDialog
from ..data.new_detail_db import NewDetailDatabase
from .excel_import_dialog import ExcelFileSelector
from .visual_import_dialog import VisualImportDialog


class NewBiddingDetailTab(QWidget):
    """新的投标明细页签"""

    data_saved = Signal()  # 数据保存信号

    def __init__(self, parent_page=None):
        super().__init__()
        self.parent_page = parent_page
        self.bidding_manager = parent_page.bidding_manager if parent_page else None
        self.db_manager = None
        self.detail_db: Optional[NewDetailDatabase] = None
        self.current_bidding_id: Optional[int] = None
        self.current_bidding_code: str = ""
        self.current_bidding_name: str = ""
        self.current_version: str = "V1.0"

        # 初始化数据库连接
        if self.bidding_manager:
            self.db_manager = self.bidding_manager.db_manager
            self.detail_db = NewDetailDatabase(self.db_manager)

        # 获取WD基础路径
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.wd_base_path = os.path.join(base_dir, "WD")

        # 初始化数据库表
        self._init_database()

        # 初始化UI
        self._setup_ui()

    def _init_database(self):
        """初始化数据库表"""
        try:
            if self.detail_db:
                self.detail_db.init_tables()
        except Exception as e:
            print(f"初始化数据库表失败: {e}")

    def _setup_ui(self):
        """设置UI布局（保持与原有明细页签一致）"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 顶部工具栏
        toolbar = self._create_toolbar()
        main_layout.addWidget(toolbar)

        # 费率设置区域
        rate_panel = self._create_rate_panel()
        main_layout.addWidget(rate_panel)

        # 树形表格区域
        tree_container = self._create_tree_container()
        main_layout.addWidget(tree_container, stretch=1)

        # 底部汇总区域
        summary_panel = self._create_summary_panel()
        main_layout.addWidget(summary_panel)

    def _create_toolbar(self) -> QFrame:
        """创建顶部工具栏"""
        toolbar = QFrame()
        toolbar.setFixedHeight(50)
        # 不设置背景色，使用应用程序全局样式

        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(10, 5, 10, 5)

        # 标题
        title = QLabel("📝 投标明细（新）")
        title.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        layout.addWidget(title)

        layout.addSpacing(20)

        # 版本选择
        layout.addWidget(QLabel("版本:"))
        self.version_combo = QComboBox()
        self.version_combo.setFixedWidth(100)
        self.version_combo.addItem("V1.0")
        layout.addWidget(self.version_combo)

        layout.addStretch()

        # Excel文件选择器
        self.excel_selector = ExcelFileSelector()
        self.excel_selector.setFixedWidth(400)
        layout.addWidget(self.excel_selector)

        layout.addSpacing(10)

        # 操作按钮
        self.import_btn = QPushButton("📥 导入Excel")
        self.import_btn.clicked.connect(self._on_import_excel)
        layout.addWidget(self.import_btn)

        self.add_btn = QPushButton("➕ 添加")
        self.add_btn.clicked.connect(self._on_add_item)
        layout.addWidget(self.add_btn)

        self.delete_btn = QPushButton("🗑️ 删除")
        self.delete_btn.clicked.connect(self._on_delete_item)
        layout.addWidget(self.delete_btn)

        self.save_btn = QPushButton("💾 保存")
        self.save_btn.clicked.connect(self._on_save)
        layout.addWidget(self.save_btn)
        layout.addWidget(self.import_btn)

        self.expand_btn = QPushButton("🔽 展开")
        self.expand_btn.clicked.connect(self._on_expand_all)
        layout.addWidget(self.expand_btn)

        self.collapse_btn = QPushButton("🔼 折叠")
        self.collapse_btn.clicked.connect(self._on_collapse_all)
        layout.addWidget(self.collapse_btn)

        return toolbar

    def _create_rate_panel(self) -> QFrame:
        """创建费率设置面板"""
        panel = QFrame()
        panel.setFixedHeight(60)
        # 不设置背景色，使用应用程序全局样式

        layout = QHBoxLayout(panel)
        layout.setContentsMargins(10, 5, 10, 5)

        # 利润费率
        layout.addWidget(QLabel("利润费率:"))
        self.profit_rate_input = QDoubleSpinBox()
        self.profit_rate_input.setRange(0, 100)
        self.profit_rate_input.setDecimals(2)
        self.profit_rate_input.setSuffix("%")
        self.profit_rate_input.setValue(0)
        self.profit_rate_input.setFixedWidth(100)
        layout.addWidget(self.profit_rate_input)

        layout.addSpacing(20)

        # 管理费费率
        layout.addWidget(QLabel("管理费费率:"))
        self.management_rate_input = QDoubleSpinBox()
        self.management_rate_input.setRange(0, 100)
        self.management_rate_input.setDecimals(2)
        self.management_rate_input.setSuffix("%")
        self.management_rate_input.setValue(0)
        self.management_rate_input.setFixedWidth(100)
        layout.addWidget(self.management_rate_input)

        layout.addSpacing(20)

        # 税金费率
        layout.addWidget(QLabel("税金费率:"))
        self.tax_rate_input = QDoubleSpinBox()
        self.tax_rate_input.setRange(0, 100)
        self.tax_rate_input.setDecimals(2)
        self.tax_rate_input.setSuffix("%")
        self.tax_rate_input.setValue(0)
        self.tax_rate_input.setFixedWidth(100)
        layout.addWidget(self.tax_rate_input)

        layout.addSpacing(30)

        # 应用费率按钮
        self.apply_rate_btn = QPushButton("✓ 应用费率")
        self.apply_rate_btn.setStyleSheet("""
            QPushButton {
                background-color: #52c41a;
                color: white;
                border: none;
                padding: 5px 15px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #73d13d;
            }
        """)
        self.apply_rate_btn.clicked.connect(self._on_apply_rates)
        layout.addWidget(self.apply_rate_btn)

        layout.addStretch()

        # 总价显示
        layout.addWidget(QLabel("总价:"))
        self.total_label = QLabel("¥ 0.00")
        self.total_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #f5222d;")
        layout.addWidget(self.total_label)

        return panel

    def _create_tree_container(self) -> QWidget:
        """创建树形表格容器"""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)

        # 创建树形控件
        self.detail_tree = QTreeWidget()
        self.detail_tree.setColumnCount(20)
        self.detail_tree.setHeaderLabels([
            "序号", "项目编码", "项目名称", "规格型号", "单位", "工程量",
            "人工单价", "主材单价", "辅材单价", "机械单价", "其他单价",
            "人工合价", "主材合价", "辅材合价", "机械合价", "其他合价",
            "利润", "管理费", "税金", "综合合价"
        ])

        # 设置列宽
        self.detail_tree.setColumnWidth(0, 60)   # 序号
        self.detail_tree.setColumnWidth(1, 100)  # 项目编码
        self.detail_tree.setColumnWidth(2, 250)  # 项目名称
        self.detail_tree.setColumnWidth(3, 150)  # 规格型号
        self.detail_tree.setColumnWidth(4, 60)   # 单位
        self.detail_tree.setColumnWidth(5, 80)   # 工程量

        # 单价列
        for col in range(6, 11):
            self.detail_tree.setColumnWidth(col, 90)

        # 合价列
        for col in range(11, 20):
            self.detail_tree.setColumnWidth(col, 90)

        # 设置表头
        header = self.detail_tree.header()
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setStretchLastSection(False)

        # 设置选择模式
        self.detail_tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.detail_tree.setSelectionBehavior(QAbstractItemView.SelectRows)

        # 启用编辑
        self.detail_tree.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)

        # 设置右键菜单
        self.detail_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.detail_tree.customContextMenuRequested.connect(self._show_context_menu)

        # 连接编辑信号
        self.detail_tree.itemChanged.connect(self._on_item_changed)

        layout.addWidget(self.detail_tree)

        return container

    def _create_summary_panel(self) -> QFrame:
        """创建底部汇总面板"""
        panel = QFrame()
        panel.setFixedHeight(80)
        # 不设置背景色，使用应用程序全局样式

        layout = QGridLayout(panel)
        layout.setContentsMargins(10, 5, 10, 5)

        # 第一行
        layout.addWidget(QLabel("人工费:"), 0, 0)
        self.summary_labor = QLabel("¥ 0.00")
        self.summary_labor.setStyleSheet("font-weight: bold;")
        layout.addWidget(self.summary_labor, 0, 1)

        layout.addWidget(QLabel("材料费:"), 0, 2)
        self.summary_material = QLabel("¥ 0.00")
        self.summary_material.setStyleSheet("font-weight: bold;")
        layout.addWidget(self.summary_material, 0, 3)

        layout.addWidget(QLabel("机械费:"), 0, 4)
        self.summary_machinery = QLabel("¥ 0.00")
        self.summary_machinery.setStyleSheet("font-weight: bold;")
        layout.addWidget(self.summary_machinery, 0, 5)

        # 第二行
        layout.addWidget(QLabel("利润:"), 1, 0)
        self.summary_profit = QLabel("¥ 0.00")
        layout.addWidget(self.summary_profit, 1, 1)

        layout.addWidget(QLabel("管理费:"), 1, 2)
        self.summary_management = QLabel("¥ 0.00")
        layout.addWidget(self.summary_management, 1, 3)

        layout.addWidget(QLabel("税金:"), 1, 4)
        self.summary_tax = QLabel("¥ 0.00")
        layout.addWidget(self.summary_tax, 1, 5)

        # 总造价
        layout.addWidget(QLabel("总造价:"), 0, 6)
        self.summary_total = QLabel("¥ 0.00")
        self.summary_total.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(self.summary_total, 0, 7, 2, 1)

        return panel

    def init_database(self, db_manager):
        """初始化数据库"""
        self.db_manager = db_manager
        self.detail_db = NewDetailDatabase(db_manager)
        return self.detail_db.init_tables()

    def load_bidding_data(self, bidding_id: int, version_code: str = "V1.0"):
        """加载投标数据"""
        if not self.detail_db:
            return

        self.current_bidding_id = bidding_id
        self.current_version = version_code

        # 清空树
        self.detail_tree.clear()

        # 加载数据
        items = self.detail_db.get_bidding_items(bidding_id, version_code)

        # 构建树形结构
        self._build_tree(items)

        # 更新汇总
        self._update_summary()

    def _build_tree(self, items: List[Dict]):
        """构建树形结构"""
        # 创建ID到树节点的映射
        item_map = {}

        # 先创建所有节点
        for item_data in items:
            tree_item = QTreeWidgetItem()
            tree_item.setData(0, Qt.UserRole, item_data['id'])

            # 设置显示文本
            self._set_item_text(tree_item, item_data)

            # 设置对齐
            for col in range(20):
                tree_item.setTextAlignment(col, Qt.AlignRight | Qt.AlignVCenter)
            tree_item.setTextAlignment(0, Qt.AlignCenter)
            tree_item.setTextAlignment(2, Qt.AlignLeft | Qt.AlignVCenter)

            # 根据类型设置颜色
            self._set_item_color(tree_item, item_data['item_type'])

            item_map[item_data['id']] = {
                'tree_item': tree_item,
                'parent_id': item_data['parent_id'],
                'level': item_data['level']
            }

        # 构建层级关系
        for item_id, item_info in item_map.items():
            parent_id = item_info['parent_id']
            tree_item = item_info['tree_item']

            if parent_id is None:
                # 根节点
                self.detail_tree.addTopLevelItem(tree_item)
            else:
                # 子节点
                parent_info = item_map.get(parent_id)
                if parent_info:
                    parent_info['tree_item'].addChild(tree_item)

    def _set_item_text(self, tree_item: QTreeWidgetItem, data: Dict):
        """设置树节点文本"""
        tree_item.setText(0, data.get('sequence', ''))
        tree_item.setText(1, data.get('code', ''))
        tree_item.setText(2, data.get('name', ''))
        tree_item.setText(3, data.get('specification', ''))
        tree_item.setText(4, data.get('unit', ''))
        tree_item.setText(5, self._format_number(data.get('quantity', 0)))

        # 单价
        tree_item.setText(6, self._format_number(data.get('labor_price', 0)))
        tree_item.setText(7, self._format_number(data.get('main_material_price', 0)))
        tree_item.setText(8, self._format_number(data.get('aux_material_price', 0)))
        tree_item.setText(9, self._format_number(data.get('machinery_price', 0)))
        tree_item.setText(10, self._format_number(data.get('other_price', 0)))

        # 合价
        tree_item.setText(11, self._format_number(data.get('labor_amount', 0)))
        tree_item.setText(12, self._format_number(data.get('main_material_amount', 0)))
        tree_item.setText(13, self._format_number(data.get('aux_material_amount', 0)))
        tree_item.setText(14, self._format_number(data.get('machinery_amount', 0)))
        tree_item.setText(15, self._format_number(data.get('other_amount', 0)))

        # 费用
        tree_item.setText(16, self._format_number(data.get('profit_amount', 0)))
        tree_item.setText(17, self._format_number(data.get('management_amount', 0)))
        tree_item.setText(18, self._format_number(data.get('tax_amount', 0)))
        tree_item.setText(19, self._format_number(data.get('comprehensive_price', 0)))

    def _set_item_color(self, tree_item: QTreeWidgetItem, item_type: str):
        """根据类型设置颜色"""
        colors = {
            'unit_project': QColor(200, 230, 255),    # 浅蓝
            'single_project': QColor(200, 255, 230),  # 浅绿
            'division': QColor(255, 255, 200),        # 浅黄
            'bill_item': QColor(255, 255, 255),       # 白色
            'quota_item': QColor(245, 245, 245),      # 浅灰
        }

        bg_color = colors.get(item_type, QColor(255, 255, 255))
        for col in range(20):
            tree_item.setBackground(col, bg_color)

    def _format_number(self, value) -> str:
        """格式化数字"""
        if value is None or value == 0:
            return ""
        return f"{float(value):,.2f}"

    def _update_summary(self):
        """更新汇总显示"""
        if not self.current_bidding_id or not self.detail_db:
            return

        totals = self.detail_db.get_bidding_totals(
            self.current_bidding_id, self.current_version
        )

        self.summary_labor.setText(f"¥ {float(totals.get('total_labor') or 0):,.2f}")
        self.summary_material.setText(f"¥ {float(totals.get('total_main_material') or 0) + float(totals.get('total_aux_material') or 0):,.2f}")
        self.summary_machinery.setText(f"¥ {float(totals.get('total_machinery') or 0):,.2f}")
        self.summary_profit.setText(f"¥ {float(totals.get('total_profit') or 0):,.2f}")
        self.summary_management.setText(f"¥ {float(totals.get('total_management') or 0):,.2f}")
        self.summary_tax.setText(f"¥ {float(totals.get('total_tax') or 0):,.2f}")
        self.summary_total.setText(f"¥ {float(totals.get('total_comprehensive') or 0):,.2f}")
        self.total_label.setText(f"¥ {float(totals.get('total_comprehensive') or 0):,.2f}")

    def _on_add_item(self):
        """添加项目"""
        if not self.current_bidding_id or not self.detail_db:
            MessageDialog.warning(self, "警告", "请先选择投标项目")
            return

        # 获取当前选中项
        current_item = self.detail_tree.currentItem()
        parent_id = None

        if current_item:
            parent_id = current_item.data(0, Qt.UserRole)

        # 弹出对话框选择类型
        types = ["单位工程", "单项工程", "分部工程", "清单项", "定额项目"]
        type_map = {
            "单位工程": "unit_project",
            "单项工程": "single_project",
            "分部工程": "division",
            "清单项": "bill_item",
            "定额项目": "quota_item"
        }

        item_type, ok = QInputDialog.getItem(self, "添加项目", "选择类型:", types, 0, False)
        if not ok:
            return

        # 输入名称
        name, ok = QInputDialog.getText(self, "添加项目", "请输入项目名称:")
        if not ok or not name:
            return

        # 创建项目
        new_id = self.detail_db.create_detail_item(
            bidding_id=self.current_bidding_id,
            item_type=type_map[item_type],
            name=name,
            parent_id=parent_id,
            version_code=self.current_version
        )

        if new_id:
            # 刷新显示
            self.load_bidding_data(self.current_bidding_id, self.current_version)

    def _on_delete_item(self):
        """删除项目"""
        current_item = self.detail_tree.currentItem()
        if not current_item:
            MessageDialog.warning(self, "警告", "请先选择要删除的项目")
            return

        item_id = current_item.data(0, Qt.UserRole)

        reply = QMessageBox.question(
            self, "确认删除",
            "确定要删除该项目及其所有子项目吗？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.detail_db.delete_item(item_id)
            self.load_bidding_data(self.current_bidding_id, self.current_version)

    def _on_save(self):
        """保存数据到数据库"""
        if not self.current_bidding_id or not self.detail_db:
            MessageDialog.warning(self, "提示", "请先选择投标")
            return

        try:
            # 先删除该投标的所有现有数据
            self.detail_db.delete_bidding_details(self.current_bidding_id, self.current_version)

            # 遍历树形结构，保存所有节点
            root_items = []
            for i in range(self.detail_tree.topLevelItemCount()):
                root_items.append(self.detail_tree.topLevelItem(i))

            # 递归保存节点
            for root_item in root_items:
                self._save_tree_item(root_item, None)

            self._update_summary()
            self.data_saved.emit()
            MessageDialog.information(self, "成功", f"数据已保存到版本 {self.current_version}")

        except Exception as e:
            MessageDialog.critical(self, "错误", f"保存失败: {str(e)}")
            print(f"[保存错误] {e}")

    def _save_tree_item(self, tree_item: QTreeWidgetItem, parent_id: int = None):
        """递归保存树节点到数据库"""
        # 获取节点数据
        item_data = tree_item.data(0, Qt.UserRole)
        if not item_data:
            return None

        # 确保 item_data 是字典
        if not isinstance(item_data, dict):
            print(f"[保存错误] item_data 不是字典: {type(item_data)} - {item_data}")
            return None

        level = item_data.get('level', 1)

        # 确定项目类型
        if level == 1:
            item_type = 'unit_project'
        elif level == 2:
            item_type = 'single_project'
        elif level == 3:
            item_type = 'division'
        elif level == 4:
            item_type = 'bill_item'
        else:
            item_type = 'quota_item'

        # 从树节点获取最新值
        quantity = self._parse_number(tree_item.text(5))
        labor_price = self._parse_number(tree_item.text(6))
        material_price = self._parse_number(tree_item.text(7))
        auxiliary_price = self._parse_number(tree_item.text(8))
        machine_price = self._parse_number(tree_item.text(9))
        other_price = self._parse_number(tree_item.text(10))

        # 创建数据库记录
        new_id = self.detail_db.create_detail_item(
            bidding_id=self.current_bidding_id,
            item_type=item_type,
            name=item_data.get('name', ''),
            parent_id=parent_id,
            sequence=item_data.get('sequence', ''),
            code=item_data.get('code', ''),
            specification=item_data.get('specification', ''),
            unit=item_data.get('unit', ''),
            quantity=quantity,
            labor_price=labor_price,
            main_material_price=material_price,
            aux_material_price=auxiliary_price,
            machinery_price=machine_price,
            other_price=other_price,
            version_code=self.current_version
        )

        # 递归保存子节点
        for i in range(tree_item.childCount()):
            child_item = tree_item.child(i)
            self._save_tree_item(child_item, new_id)

        return new_id

    def _parse_number(self, text: str) -> float:
        """解析数字文本"""
        if not text:
            return 0.0
        try:
            # 移除千分位分隔符
            cleaned = text.replace(',', '').replace('¥', '').strip()
            return float(cleaned)
        except (ValueError, TypeError):
            return 0.0

    def _on_import_excel(self):
        """导入Excel明细"""
        if not self.current_bidding_id:
            MessageDialog.warning(self, "提示", "请先选择投标")
            return

        excel_path = self.excel_selector.get_selected_file()
        if not excel_path:
            MessageDialog.warning(self, "提示", "请先选择Excel文件")
            return

        # 打开可视化导入对话框
        # 检测当前主题
        is_dark = self._is_dark_theme()
        dialog = VisualImportDialog(excel_path, self.current_bidding_name, "", self, is_dark)
        if dialog.exec() == VisualImportDialog.Accepted:
            imported_data = dialog.get_imported_data()
            if imported_data:
                self._build_tree_from_imported_data(imported_data)
                # 不再显示中间弹窗，进度条和成功提示已在导入对话框中完成

    def _build_tree_from_imported_data(self, data: List[Dict]):
        """从导入的数据构建树形结构 - 与原明细页签逻辑一致"""
        from PySide6.QtWidgets import QProgressDialog

        if not data:
            return

        # 清空现有树
        self.detail_tree.clear()

        # 创建虚拟的单位工程作为根节点（level 1）
        root_item = QTreeWidgetItem(self.detail_tree)
        root_item.setText(0, "1")  # 序号
        root_item.setText(2, self.current_bidding_name or "投标汇总")  # 项目名称
        root_item.setData(0, Qt.UserRole, {
            'level': 1,
            'sequence': '1',
            'name': self.current_bidding_name or "投标汇总",
            'code': '',
            'specification': '',
            'unit': '',
            'quantity': 0,
            'labor_price': 0,
            'material_price': 0,
            'auxiliary_price': 0,
            'machine_price': 0,
            'other_price': 0,
            'unit_price': 0,
        })
        # 根节点加粗
        font = QFont("Microsoft YaHei", 10, QFont.Bold)
        for col in range(20):
            root_item.setFont(col, font)

        # 创建进度对话框
        progress = QProgressDialog("正在构建明细数据...", "取消", 0, len(data), self)
        progress.setWindowModality(Qt.WindowModal)
        progress.setWindowTitle("导入进度")
        progress.setMinimumDuration(0)
        progress.setValue(0)
        progress.setMinimumSize(600, 200)

        # 使用栈构建层级结构 - (层级, 树节点)
        # 初始栈包含根节点（单位工程，level 1）
        stack = [(1, root_item)]

        for idx, item_data in enumerate(data):
            # 更新进度
            if idx % 10 == 0:
                progress.setValue(idx)
                progress.setLabelText(f"正在构建明细数据... ({idx}/{len(data)})\n当前: {item_data.get('sequence', '')} {item_data.get('name', '')[:20]}")
                QApplication.processEvents()

                if progress.wasCanceled():
                    break

            # 获取原始层级（VisualImportDialog 返回的层级：分部1-5级，清单项=分部级+1）
            raw_level = item_data.get('level', 2)
            is_division = item_data.get('is_division', False)

            # 调整层级以匹配我们的结构：
            # - 创建虚拟的单位工程（level 1）作为根节点
            # - 一级分部 -> level 2（单项工程）
            # - 二级分部 -> level 3（分部工程）
            # - 清单项在一级分部下 -> level 3（分部工程下的清单）
            # - 清单项在二级分部下 -> level 4（清单项）
            if is_division:
                level = raw_level + 1  # 分部：1->2, 2->3, 3->4, 4->5, 5->6
            else:
                level = raw_level + 1  # 清单项：原level+1

            # 限制最大层级为5
            level = min(level, 5)

            # 找到正确的父节点
            while stack and stack[-1][0] >= level:
                stack.pop()

            parent_tree_item = stack[-1][1] if stack else None

            # 创建树节点
            tree_item = QTreeWidgetItem(parent_tree_item if parent_tree_item else self.detail_tree)

            # 设置基本数据 - 按照Excel中的列顺序
            tree_item.setText(0, str(item_data.get('sequence', '')))  # 序号
            tree_item.setText(1, str(item_data.get('code', '')))     # 项目编码
            tree_item.setText(2, str(item_data.get('name', '')))     # 项目名称
            tree_item.setText(3, str(item_data.get('specification', '')))  # 规格型号
            tree_item.setText(4, str(item_data.get('unit', '')))     # 单位

            # 工程量
            quantity = float(item_data.get('quantity', 0))
            tree_item.setText(5, self._format_number(quantity))

            # 单价（支持从Excel导入）
            labor_price = float(item_data.get('labor_unit_price', item_data.get('labor_price', 0)))
            material_price = float(item_data.get('material_unit_price', item_data.get('main_material_price', 0)))
            auxiliary_price = float(item_data.get('auxiliary_unit_price', item_data.get('aux_material_price', 0)))
            machine_price = float(item_data.get('machine_unit_price', item_data.get('machinery_price', 0)))
            other_price = float(item_data.get('other_unit_price', item_data.get('other_price', 0)))
            unit_price = float(item_data.get('unit_price', item_data.get('comprehensive_price', 0)))

            tree_item.setText(6, self._format_number(labor_price))      # 人工单价
            tree_item.setText(7, self._format_number(material_price))   # 主材单价
            tree_item.setText(8, self._format_number(auxiliary_price))  # 辅材单价
            tree_item.setText(9, self._format_number(machine_price))    # 机械单价
            tree_item.setText(10, self._format_number(other_price))     # 其他单价

            # 计算合价
            labor_total = quantity * labor_price
            material_total = quantity * material_price
            auxiliary_total = quantity * auxiliary_price
            machine_total = quantity * machine_price
            other_total = quantity * other_price
            total_price = quantity * unit_price

            tree_item.setText(11, self._format_number(labor_total))      # 人工合价
            tree_item.setText(12, self._format_number(material_total))   # 主材合价
            tree_item.setText(13, self._format_number(auxiliary_total))  # 辅材合价
            tree_item.setText(14, self._format_number(machine_total))    # 机械合价
            tree_item.setText(15, self._format_number(other_total))      # 其他合价

            # 费率计算（使用当前输入框的值）
            profit_rate = self.profit_rate_input.value() / 100
            management_rate = self.management_rate_input.value() / 100
            tax_rate = self.tax_rate_input.value() / 100

            profit_total = total_price * profit_rate
            management_total = (total_price + profit_total) * management_rate
            tax_total = (total_price + profit_total + management_total) * tax_rate
            comprehensive_total = total_price + profit_total + management_total + tax_total

            tree_item.setText(16, self._format_number(profit_total))       # 利润
            tree_item.setText(17, self._format_number(management_total))   # 管理费
            tree_item.setText(18, self._format_number(tax_total))          # 税金
            tree_item.setText(19, self._format_number(comprehensive_total)) # 综合合价

            # 存储原始数据
            tree_item.setData(0, Qt.UserRole, {
                'level': level,
                'sequence': item_data.get('sequence', ''),
                'name': item_data.get('name', ''),
                'code': item_data.get('code', ''),
                'specification': item_data.get('specification', ''),
                'unit': item_data.get('unit', ''),
                'quantity': quantity,
                'labor_price': labor_price,
                'material_price': material_price,
                'auxiliary_price': auxiliary_price,
                'machine_price': machine_price,
                'other_price': other_price,
                'unit_price': unit_price,
            })

            # 设置对齐
            tree_item.setTextAlignment(0, Qt.AlignCenter)
            for col in range(5, 20):
                tree_item.setTextAlignment(col, Qt.AlignRight | Qt.AlignVCenter)

            # 一级节点加粗
            if level == 1:
                font = QFont("Microsoft YaHei", 10, QFont.Bold)
                for col in range(20):
                    tree_item.setFont(col, font)

            # 将当前节点加入栈
            stack.append((level, tree_item))

        progress.setValue(len(data))
        progress.close()

        # 展开所有节点
        self.detail_tree.expandAll()

        # 计算父节点汇总值（从子节点向上汇总）
        self._calculate_parent_totals()

        # 更新汇总
        self._update_summary()

    def _calculate_parent_totals(self):
        """计算所有父节点的汇总值（从叶子节点向上汇总）"""
        # 从底层向上逐层计算
        max_level = 0
        for i in range(self.detail_tree.topLevelItemCount()):
            max_level = max(max_level, self._get_max_level(self.detail_tree.topLevelItem(i)))

        # 从最大层级到第1层，逐层向上汇总
        for level in range(max_level, 0, -1):
            for i in range(self.detail_tree.topLevelItemCount()):
                self._update_parent_from_children(self.detail_tree.topLevelItem(i), level)

    def _get_max_level(self, item: QTreeWidgetItem) -> int:
        """获取节点的最大层级"""
        item_data = item.data(0, Qt.UserRole)
        if not item_data:
            return 0

        current_level = item_data.get('level', 1)
        max_child_level = current_level

        for i in range(item.childCount()):
            max_child_level = max(max_child_level, self._get_max_level(item.child(i)))

        return max_child_level

    def _update_parent_from_children(self, item: QTreeWidgetItem, target_level: int):
        """从子节点更新父节点的值 - 递归更新所有层级"""
        item_data = item.data(0, Qt.UserRole)
        if not item_data:
            return

        current_level = item_data.get('level', 1)

        # 先递归处理子节点（确保子节点先被更新）
        for i in range(item.childCount()):
            self._update_parent_from_children(item.child(i), target_level)

        # 如果当前节点是要更新的层级，且有子节点，汇总子节点的值
        if current_level == target_level and item.childCount() > 0:
            # 汇总所有子节点的值
            total_quantity = 0.0
            total_labor = 0.0
            total_material = 0.0
            total_auxiliary = 0.0
            total_machine = 0.0
            total_other = 0.0
            total_profit = 0.0
            total_management = 0.0
            total_tax = 0.0
            total_comprehensive = 0.0

            for i in range(item.childCount()):
                child = item.child(i)
                try:
                    total_quantity += self._parse_number(child.text(5))
                    total_labor += self._parse_number(child.text(11))
                    total_material += self._parse_number(child.text(12))
                    total_auxiliary += self._parse_number(child.text(13))
                    total_machine += self._parse_number(child.text(14))
                    total_other += self._parse_number(child.text(15))
                    total_profit += self._parse_number(child.text(16))
                    total_management += self._parse_number(child.text(17))
                    total_tax += self._parse_number(child.text(18))
                    total_comprehensive += self._parse_number(child.text(19))
                except Exception as e:
                    print(f"[汇总错误] {e}")
                    pass

            # 更新父节点的显示值
            item.setText(5, self._format_number(total_quantity))   # 工程量
            item.setText(11, self._format_number(total_labor))     # 人工合价
            item.setText(12, self._format_number(total_material))  # 主材合价
            item.setText(13, self._format_number(total_auxiliary)) # 辅材合价
            item.setText(14, self._format_number(total_machine))   # 机械合价
            item.setText(15, self._format_number(total_other))     # 其他合价
            item.setText(16, self._format_number(total_profit))    # 利润
            item.setText(17, self._format_number(total_management)) # 管理费
            item.setText(18, self._format_number(total_tax))       # 税金
            item.setText(19, self._format_number(total_comprehensive)) # 综合合价

            # 更新单价（合价 / 工程量）
            if total_quantity > 0:
                item.setText(6, self._format_number(total_labor / total_quantity))
                item.setText(7, self._format_number(total_material / total_quantity))
                item.setText(8, self._format_number(total_auxiliary / total_quantity))
                item.setText(9, self._format_number(total_machine / total_quantity))
                item.setText(10, self._format_number(total_other / total_quantity))

            # 更新存储的数据
            item_data['quantity'] = total_quantity
            item_data['labor_price'] = total_labor / total_quantity if total_quantity > 0 else 0
            item_data['material_price'] = total_material / total_quantity if total_quantity > 0 else 0
            item_data['auxiliary_price'] = total_auxiliary / total_quantity if total_quantity > 0 else 0
            item_data['machine_price'] = total_machine / total_quantity if total_quantity > 0 else 0
            item_data['other_price'] = total_other / total_quantity if total_quantity > 0 else 0
            item.setData(0, Qt.UserRole, item_data)

            print(f"[汇总] Level {current_level}: {item_data.get('name', '')} - 综合合价: {total_comprehensive:,.2f}")

    def _format_number(self, value) -> str:
        """格式化数字显示"""
        if value is None:
            return ""
        try:
            return f"{float(value):,.2f}"
        except (ValueError, TypeError):
            return str(value)

    def _update_summary(self):
        """更新底部汇总面板"""
        total_labor = 0.0
        total_material = 0.0
        total_auxiliary = 0.0
        total_machine = 0.0
        total_other = 0.0
        total_comprehensive = 0.0

        # 遍历所有顶层节点
        for i in range(self.detail_tree.topLevelItemCount()):
            item = self.detail_tree.topLevelItem(i)
            self._accumulate_item_values(item, {
                'labor': total_labor,
                'material': total_material,
                'auxiliary': total_auxiliary,
                'machine': total_machine,
                'other': total_other,
                'comprehensive': total_comprehensive
            })

        # 更新显示
        self.summary_labor.setText(f"¥ {total_labor:,.2f}")
        self.summary_material.setText(f"¥ {total_material:,.2f}")
        self.summary_machinery.setText(f"¥ {total_machine:,.2f}")
        self.summary_total.setText(f"¥ {total_comprehensive:,.2f}")

    def _accumulate_item_values(self, item, totals):
        """累加节点的值"""
        try:
            # 累加当前节点
            labor = float(item.text(11).replace(',', '')) if item.text(11) else 0
            material = float(item.text(12).replace(',', '')) if item.text(12) else 0
            auxiliary = float(item.text(13).replace(',', '')) if item.text(13) else 0
            machine = float(item.text(14).replace(',', '')) if item.text(14) else 0
            other = float(item.text(15).replace(',', '')) if item.text(15) else 0
            comprehensive = float(item.text(19).replace(',', '')) if item.text(19) else 0

            totals['labor'] += labor
            totals['material'] += material
            totals['auxiliary'] += auxiliary
            totals['machine'] += machine
            totals['other'] += other
            totals['comprehensive'] += comprehensive
        except:
            pass

        # 递归累加子节点
        for i in range(item.childCount()):
            self._accumulate_item_values(item.child(i), totals)

    def get_excel_directory(self) -> str:
        """获取Excel文件目录"""
        if not self.current_bidding_id:
            return ""

        if not self.wd_base_path:
            return ""

        try:
            # 获取项目名称
            bidding = self.bidding_manager.get_bidding(self.current_bidding_id) if self.bidding_manager else None
            if not bidding:
                return ""

            project_name = "未知项目"
            if hasattr(self.bidding_manager, 'project_manager') and self.bidding_manager.project_manager:
                project = self.bidding_manager.project_manager.get_project(bidding.project_id)
                if project and hasattr(project, 'name'):
                    project_name = project.name

            # 构建路径: WD/项目名/投标附件/
            folder_path = os.path.join(self.wd_base_path, project_name, "投标附件")
            os.makedirs(folder_path, exist_ok=True)
            print(f"[get_excel_directory] Excel目录: {folder_path}")
            return folder_path
        except Exception as e:
            print(f"[get_excel_directory] 错误: {e}")
            return ""

    def _on_expand_all(self):
        """展开所有"""
        self.detail_tree.expandAll()

    def _on_collapse_all(self):
        """折叠所有"""
        self.detail_tree.collapseAll()

    def _on_apply_rates(self):
        """应用费率到树形控件中的所有节点"""
        # 确认对话框
        reply = QMessageBox.question(
            self, "确认应用",
            f"应用费率到所有清单项？\n"
            f"利润: {self.profit_rate_input.value()}%\n"
            f"管理费: {self.management_rate_input.value()}%\n"
            f"税金: {self.tax_rate_input.value()}%",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            # 获取费率
            profit_rate = self.profit_rate_input.value() / 100
            management_rate = self.management_rate_input.value() / 100
            tax_rate = self.tax_rate_input.value() / 100

            # 遍历所有节点并重新计算
            for i in range(self.detail_tree.topLevelItemCount()):
                self._apply_rates_to_item(
                    self.detail_tree.topLevelItem(i),
                    profit_rate, management_rate, tax_rate
                )

            # 更新汇总
            self._update_summary()

            MessageDialog.information(self, "成功", "费率已应用到当前数据，请保存以持久化")

    def _apply_rates_to_item(self, item: QTreeWidgetItem,
                             profit_rate: float, management_rate: float, tax_rate: float):
        """递归应用费率到节点"""
        try:
            # 获取工程量
            quantity = self._parse_number(item.text(5))

            # 获取单价
            labor_price = self._parse_number(item.text(6))
            material_price = self._parse_number(item.text(7))
            auxiliary_price = self._parse_number(item.text(8))
            machine_price = self._parse_number(item.text(9))
            other_price = self._parse_number(item.text(10))

            # 计算合价（直接费）
            labor_total = quantity * labor_price
            material_total = quantity * material_price
            auxiliary_total = quantity * auxiliary_price
            machine_total = quantity * machine_price
            other_total = quantity * other_price
            direct_cost = labor_total + material_total + auxiliary_total + machine_total + other_total

            # 计算利润、管理费、税金
            profit_total = direct_cost * profit_rate
            management_total = (direct_cost + profit_total) * management_rate
            tax_total = (direct_cost + profit_total + management_total) * tax_rate
            comprehensive_total = direct_cost + profit_total + management_total + tax_total

            # 更新显示
            item.setText(11, self._format_number(labor_total))
            item.setText(12, self._format_number(material_total))
            item.setText(13, self._format_number(auxiliary_total))
            item.setText(14, self._format_number(machine_total))
            item.setText(15, self._format_number(other_total))
            item.setText(16, self._format_number(profit_total))
            item.setText(17, self._format_number(management_total))
            item.setText(18, self._format_number(tax_total))
            item.setText(19, self._format_number(comprehensive_total))

        except Exception as e:
            print(f"[应用费率] 错误: {e}")

        # 递归处理子节点
        for i in range(item.childCount()):
            self._apply_rates_to_item(item.child(i), profit_rate, management_rate, tax_rate)

    def _on_item_changed(self, item: QTreeWidgetItem, column: int):
        """单元格编辑完成"""
        # 实现实时保存逻辑
        pass

    def _show_context_menu(self, position):
        """显示右键菜单"""
        menu = QMenu(self)

        add_action = QAction("添加子项目", self)
        add_action.triggered.connect(self._on_add_item)
        menu.addAction(add_action)

        delete_action = QAction("删除", self)
        delete_action.triggered.connect(self._on_delete_item)
        menu.addAction(delete_action)

        menu.exec(self.detail_tree.viewport().mapToGlobal(position))

    def on_bidding_selected(self, bidding_id: int, bidding_code: str = None):
        """投标被选中（供父页面调用）"""
        self.current_bidding_id = bidding_id
        self.current_bidding_code = bidding_code or ""

        # 获取投标名称
        if self.bidding_manager and bidding_id:
            bidding = self.bidding_manager.get_bidding(bidding_id)
            if bidding:
                self.current_bidding_name = bidding.bidding_name

        # 更新Excel文件选择器目录
        excel_dir = self.get_excel_directory()
        if hasattr(self, 'excel_selector') and self.excel_selector:
            self.excel_selector.set_directory(excel_dir)

        # 加载数据
        if bidding_id:
            self.load_bidding_data(bidding_id)

    def load_data(self):
        """加载数据（供父页面调用）"""
        if self.current_bidding_id:
            self.load_bidding_data(self.current_bidding_id, self.current_version)

    def _is_dark_theme(self) -> bool:
        """检测当前是否为深色主题"""
        # 获取应用程序的样式表
        app = QApplication.instance()
        if app:
            # 检查主窗口的背景色
            from PySide6.QtWidgets import QMainWindow
            main_window = None
            for widget in app.topLevelWidgets():
                if isinstance(widget, QMainWindow):
                    main_window = widget
                    break

            if main_window:
                # 获取背景色
                palette = main_window.palette()
                bg_color = palette.color(main_window.backgroundRole())
                # 如果背景色较暗（RGB平均值 < 128），认为是深色主题
                brightness = (bg_color.red() + bg_color.green() + bg_color.blue()) / 3
                return brightness < 128

        return False
