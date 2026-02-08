"""
新投标汇总表页签 - 使用数据库计算模式
基于new_bidding_details表的数据进行层级汇总
"""
import os
from typing import List, Dict, Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTreeWidget,
    QTreeWidgetItem, QHeaderView, QAbstractItemView, QComboBox,
    QMenu, QMessageBox, QDialog
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor, QAction

from ui.fluent_widgets import PushButton, PrimaryPushButton
from ui.message_dialog import MessageDialog
from ..data.new_detail_db import NewDetailDatabase
from .excel_import_dialog import ExcelImportDialog, ExcelFileSelector


class NewBiddingSummaryTab(QWidget):
    """新投标汇总表页签 - 数据库计算模式"""

    def __init__(self, parent_page):
        super().__init__()
        self.parent_page = parent_page
        self.bidding_manager = parent_page.bidding_manager if parent_page else None
        
        # 初始化数据库连接
        if self.bidding_manager:
            self.db_manager = self.bidding_manager.db_manager
            self.detail_db = NewDetailDatabase(self.db_manager)
        else:
            self.db_manager = None
            self.detail_db = NewDetailDatabase()

        self.current_bidding_id = None
        self.current_bidding_code = None
        self.current_bidding_name = None
        self.current_version = "V1.0"

        # 锁定状态
        self.is_locked = False
        self.locked_bidding_id = None
        self.locked_bidding_info = ""

        # 获取WD基础路径
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.wd_base_path = os.path.join(base_dir, "WD")

        # 初始化数据库表
        self._init_database()

        self.setup_ui()

    def _init_database(self):
        """初始化数据库表"""
        try:
            if self.detail_db:
                self.detail_db.init_tables()
        except Exception as e:
            print(f"初始化数据库表失败: {e}")

    def setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        # 工具栏
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        # 投标选择
        toolbar.addWidget(QLabel("投标:"))
        self.bidding_combo = QComboBox()
        self.bidding_combo.setMinimumWidth(300)
        self.bidding_combo.currentIndexChanged.connect(self.on_bidding_changed)
        toolbar.addWidget(self.bidding_combo)

        # 锁定/解锁按钮
        self.lock_btn = PushButton("🔒")
        self.lock_btn.setFixedWidth(40)
        self.lock_btn.setToolTip("点击解锁后可切换投标项目")
        self.lock_btn.clicked.connect(self.on_lock_toggle)
        toolbar.addWidget(self.lock_btn)

        # 状态标签
        self.status_label = QLabel("")
        self.status_label.setMinimumWidth(120)
        toolbar.addWidget(self.status_label)

        toolbar.addStretch()

        # 版本选择
        toolbar.addWidget(QLabel("版本:"))
        self.version_combo = QComboBox()
        self.version_combo.setMinimumWidth(120)
        self.version_combo.currentIndexChanged.connect(self.on_version_changed)
        toolbar.addWidget(self.version_combo)

        # 版本管理按钮
        self.new_version_btn = PushButton("➕ 新版本")
        self.new_version_btn.clicked.connect(self.on_new_version)
        toolbar.addWidget(self.new_version_btn)

        self.delete_version_btn = PushButton("🗑️")
        self.delete_version_btn.setFixedWidth(40)
        self.delete_version_btn.clicked.connect(self.on_delete_version)
        toolbar.addWidget(self.delete_version_btn)

        layout.addLayout(toolbar)

        # Excel导入工具栏
        excel_toolbar = QHBoxLayout()
        excel_toolbar.setSpacing(10)

        # Excel文件选择器
        self.excel_selector = ExcelFileSelector()
        excel_toolbar.addWidget(self.excel_selector)

        # 导入按钮
        self.import_excel_btn = PrimaryPushButton("📥 导入Excel")
        self.import_excel_btn.clicked.connect(self.on_import_excel)
        excel_toolbar.addWidget(self.import_excel_btn)

        excel_toolbar.addStretch()

        # 保存按钮
        self.save_btn = PrimaryPushButton("💾 保存")
        self.save_btn.clicked.connect(self.on_save)
        excel_toolbar.addWidget(self.save_btn)

        layout.addLayout(excel_toolbar)

        # 操作工具栏
        action_toolbar = QHBoxLayout()
        action_toolbar.setSpacing(10)

        # 展开/折叠按钮
        self.expand_btn = PushButton("📂 展开")
        self.expand_btn.clicked.connect(self.expand_all)
        action_toolbar.addWidget(self.expand_btn)

        self.collapse_btn = PushButton("📁 折叠")
        self.collapse_btn.clicked.connect(self.collapse_all)
        action_toolbar.addWidget(self.collapse_btn)

        action_toolbar.addSpacing(20)

        # 刷新按钮
        self.refresh_btn = PushButton("🔄 刷新")
        self.refresh_btn.clicked.connect(self.refresh_data)
        action_toolbar.addWidget(self.refresh_btn)

        action_toolbar.addStretch()

        # 总价显示
        action_toolbar.addWidget(QLabel("总价:"))
        self.total_label = QLabel("¥ 0.00")
        font = QFont("Microsoft YaHei", 12, QFont.Bold)
        self.total_label.setFont(font)
        action_toolbar.addWidget(self.total_label)

        layout.addLayout(action_toolbar)

        # 树形控件
        self.summary_tree = QTreeWidget()
        self.summary_tree.setColumnCount(13)

        self.summary_tree.setHeaderLabels([
            "序号", "工程项目及费用名称", "人工费", "主材费", "辅材费",
            "机械费", "其他费", "直接费", "利润", "管理费", "税金", "综合合价", "全费用单价"
        ])

        self.summary_tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.summary_tree.setAlternatingRowColors(True)
        self.summary_tree.setUniformRowHeights(True)

        # 设置列宽
        header = self.summary_tree.header()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        for col in range(2, 13):
            header.setSectionResizeMode(col, QHeaderView.Fixed)

        self.summary_tree.setColumnWidth(0, 80)
        self.summary_tree.setColumnWidth(2, 100)
        self.summary_tree.setColumnWidth(3, 100)
        self.summary_tree.setColumnWidth(4, 100)
        self.summary_tree.setColumnWidth(5, 100)
        self.summary_tree.setColumnWidth(6, 100)
        self.summary_tree.setColumnWidth(7, 100)
        self.summary_tree.setColumnWidth(8, 100)
        self.summary_tree.setColumnWidth(9, 100)
        self.summary_tree.setColumnWidth(10, 100)
        self.summary_tree.setColumnWidth(11, 120)
        self.summary_tree.setColumnWidth(12, 120)

        # 启用右键菜单
        self.summary_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.summary_tree.customContextMenuRequested.connect(self.show_context_menu)

        # 双击事件
        self.summary_tree.itemDoubleClicked.connect(self.on_item_double_clicked)

        layout.addWidget(self.summary_tree)

        # 加载投标列表
        self.load_bidding_combo()

    def load_bidding_combo(self):
        """加载投标列表"""
        self.bidding_combo.clear()
        self.bidding_combo.addItem("请选择投标...", None)

        if not self.bidding_manager:
            return

        biddings = self.bidding_manager.get_biddings()
        for bidding in biddings:
            project_name = ""
            if self.parent_page and hasattr(self.parent_page, '_get_project_name'):
                project_name = self.parent_page._get_project_name(bidding.project_id)

            if project_name:
                display_text = f"{project_name}-{bidding.bidding_name}"
            else:
                display_text = f"{bidding.bidding_code}-{bidding.bidding_name}"

            self.bidding_combo.addItem(display_text, bidding.id)

    def on_bidding_changed(self, index):
        """投标选择改变"""
        if index > 0:
            bidding_id = self.bidding_combo.currentData()

            # 检查锁定状态
            if self.is_locked and self.locked_bidding_id is not None:
                if bidding_id != self.locked_bidding_id:
                    MessageDialog.warning(self, "提示", f"当前投标已锁定，请先解锁后再切换投标项目")
                    self._restore_locked_bidding()
                    return

            if not self.bidding_manager:
                return

            bidding = self.bidding_manager.get_bidding(bidding_id)
            if bidding:
                self.current_bidding_id = bidding_id
                self.current_bidding_code = bidding.bidding_code
                self.current_bidding_name = bidding.bidding_name

                if not self.is_locked or self.locked_bidding_id is None:
                    self.locked_bidding_id = bidding_id
                    self.locked_bidding_info = f"{bidding.bidding_code} - {bidding.bidding_name}"
                    self.is_locked = True
                    self._update_lock_ui()

                self.set_status("加载中...", "loading")
                self.load_version_combo()
                self.load_data()

                self._notify_parent_bidding_changed(bidding_id, bidding.bidding_code)
                self.set_status("加载完成", "success", 3000)
        else:
            self.current_bidding_id = None
            self.current_bidding_code = None
            self.current_bidding_name = None
            self.version_combo.clear()
            self.summary_tree.clear()
            self.calculate_total()

    def _notify_parent_bidding_changed(self, bidding_id: int, bidding_code: str):
        """通知父页面投标改变"""
        if hasattr(self.parent_page, 'current_bidding_id'):
            self.parent_page.current_bidding_id = bidding_id
            self.parent_page.current_bidding_code = bidding_code

    def on_lock_toggle(self):
        """切换锁定状态"""
        if self.current_bidding_id is None:
            MessageDialog.warning(self, "提示", "请先选择一个投标项目")
            return

        self.is_locked = not self.is_locked

        if self.is_locked:
            self.locked_bidding_id = self.current_bidding_id
            bidding = self.bidding_manager.get_bidding(self.current_bidding_id)
            if bidding:
                self.locked_bidding_info = f"{bidding.bidding_code} - {bidding.bidding_name}"
            self.set_status("已锁定", "success", 2000)
        else:
            self.set_status("已解锁，可切换投标", "info", 3000)

        self._update_lock_ui()

    def _update_lock_ui(self):
        """更新锁定状态UI"""
        if self.is_locked:
            self.lock_btn.setText("🔒")
            self.lock_btn.setToolTip(f"已锁定: {self.locked_bidding_info}\n点击解锁后可切换投标项目")
            self.bidding_combo.setEnabled(False)
        else:
            self.lock_btn.setText("🔓")
            self.lock_btn.setToolTip("点击锁定当前投标项目")
            self.bidding_combo.setEnabled(True)

    def _restore_locked_bidding(self):
        """恢复下拉框到锁定的投标"""
        if self.locked_bidding_id is None:
            return

        for i in range(self.bidding_combo.count()):
            if self.bidding_combo.itemData(i) == self.locked_bidding_id:
                self.bidding_combo.setCurrentIndex(i)
                return

    def set_status(self, message: str, status_type: str = "info", timeout: int = 0):
        """设置状态栏消息"""
        colors = {
            "info": "#666666",
            "success": "#52c41a",
            "loading": "#1890ff",
            "error": "#ff4d4f"
        }
        color = colors.get(status_type, "#666666")

        self.status_label.setText(message)
        self.status_label.setStyleSheet(f"color: {color}; font-weight: bold;")

        if timeout > 0:
            from PySide6.QtCore import QTimer
            QTimer.singleShot(timeout, lambda: self.status_label.setText(""))

    def load_version_combo(self):
        """加载版本列表"""
        self.version_combo.clear()

        if not self.current_bidding_id:
            return

        versions = self.detail_db.get_versions(self.current_bidding_id)

        if not versions:
            # 自动创建首个版本
            self.detail_db.create_version(
                self.current_bidding_id,
                "V1.0",
                "初始版本",
                ""
            )
            versions = self.detail_db.get_versions(self.current_bidding_id)

        for version in versions:
            version_id = version.get('id')
            version_code = version.get('version_code', 'V1.0')
            version_name = version.get('version_name', '')
            is_active = version.get('is_active', False)

            display_text = f"{version_code}"
            if version_name:
                display_text += f" - {version_name}"
            if is_active:
                display_text += " (当前)"

            self.version_combo.addItem(display_text, version_code)

    def on_version_changed(self, index):
        """版本选择改变"""
        if index < 0 or not self.current_bidding_id:
            return

        version_code = self.version_combo.currentData()
        if not version_code:
            return

        self.current_version = version_code
        self.set_status("正在加载版本数据...", "loading")
        self.load_data()
        self.set_status(f"已加载版本 {version_code}", "success", 3000)

    def on_new_version(self):
        """创建新版本"""
        if not self.current_bidding_id:
            MessageDialog.warning(self, "提示", "请先选择投标")
            return

        # 获取当前所有版本
        versions = self.detail_db.get_versions(self.current_bidding_id)

        # 生成新版本号
        if versions:
            latest_version = versions[0].get('version_code', 'V1.0')
            try:
                version_num = float(latest_version.replace('V', '').replace('v', ''))
                new_version = f"V{version_num + 1:.1f}"
            except:
                new_version = f"V{len(versions) + 1}.0"
        else:
            new_version = "V1.0"

        # 弹出对话框输入版本信息
        from PySide6.QtWidgets import QInputDialog, QLineEdit

        version_name, ok = QInputDialog.getText(
            self, "新建版本", "版本名称:",
            QLineEdit.Normal, f"版本 {new_version}"
        )

        if not ok:
            return

        # 复制当前版本数据到新版本
        success = self.detail_db.copy_version(
            self.current_bidding_id,
            self.current_version,
            new_version
        )

        if success:
            MessageDialog.information(self, "成功", f"新版本 {new_version} 已创建")
            self.load_version_combo()
            # 选中新版本
            for i in range(self.version_combo.count()):
                if self.version_combo.itemData(i) == new_version:
                    self.version_combo.setCurrentIndex(i)
                    break
        else:
            MessageDialog.critical(self, "错误", "创建版本失败")

    def on_delete_version(self):
        """删除当前版本"""
        if not self.current_bidding_id:
            MessageDialog.warning(self, "提示", "请先选择投标")
            return

        version_code = self.version_combo.currentData()
        if not version_code:
            MessageDialog.warning(self, "提示", "请先选择要删除的版本")
            return

        reply = MessageDialog.question(
            self, "确认删除",
            f"确定要删除版本 {version_code} 吗？\n此操作不可恢复！",
            MessageDialog.Yes | MessageDialog.No,
            MessageDialog.No
        )

        if reply != MessageDialog.Yes:
            return

        success = self.detail_db.delete_version(
            self.current_bidding_id,
            version_code
        )

        if success:
            MessageDialog.information(self, "成功", "版本已删除")
            self.load_version_combo()
            self.load_data()
        else:
            MessageDialog.critical(self, "错误", "删除版本失败")

    def load_data(self):
        """加载汇总数据"""
        if not self.current_bidding_id:
            return

        self.summary_tree.clear()

        # 从数据库获取层级数据
        items = self.detail_db.get_hierarchical_items(
            self.current_bidding_id,
            self.current_version
        )

        if not items:
            self.calculate_total()
            return

        # 构建树形结构
        self._build_tree(items)
        self.calculate_total()

    def _build_tree(self, items: List[Dict]):
        """构建树形结构"""
        # 创建ID到树节点的映射
        id_to_tree_item = {}

        for item in items:
            item_id = item.get('id')
            parent_id = item.get('parent_id')
            item_type = item.get('item_type', '')

            # 创建树节点
            tree_item = QTreeWidgetItem()
            self._update_tree_item(tree_item, item)

            # 设置颜色
            self._set_item_color(tree_item, item_type)

            # 确定父节点
            if parent_id and parent_id in id_to_tree_item:
                parent_tree_item = id_to_tree_item[parent_id]
                parent_tree_item.addChild(tree_item)
                parent_tree_item.setExpanded(True)
            else:
                self.summary_tree.addTopLevelItem(tree_item)

            # 保存映射
            if item_id:
                id_to_tree_item[item_id] = tree_item

        # 展开所有节点
        self.summary_tree.expandAll()

    def _update_tree_item(self, tree_item: QTreeWidgetItem, item: Dict):
        """更新树节点显示"""
        tree_item.setText(0, item.get('sequence', ''))
        tree_item.setText(1, item.get('name', ''))
        tree_item.setText(2, f"{item.get('labor_amount', 0):,.2f}")
        tree_item.setText(3, f"{item.get('main_material_amount', 0):,.2f}")
        tree_item.setText(4, f"{item.get('aux_material_amount', 0):,.2f}")
        tree_item.setText(5, f"{item.get('machine_amount', 0):,.2f}")
        tree_item.setText(6, f"{item.get('other_amount', 0):,.2f}")
        tree_item.setText(7, f"{item.get('direct_cost', 0):,.2f}")
        tree_item.setText(8, f"{item.get('profit_amount', 0):,.2f}")
        tree_item.setText(9, f"{item.get('management_amount', 0):,.2f}")
        tree_item.setText(10, f"{item.get('tax_amount', 0):,.2f}")
        tree_item.setText(11, f"{item.get('comprehensive_price', 0):,.2f}")
        tree_item.setText(12, f"{item.get('unit_price', 0):,.2f}")

        # 存储数据
        tree_item.setData(0, Qt.UserRole, item)

        # 设置文本对齐
        tree_item.setTextAlignment(0, Qt.AlignCenter)
        for col in range(2, 13):
            tree_item.setTextAlignment(col, Qt.AlignRight | Qt.AlignVCenter)

    def _set_item_color(self, tree_item: QTreeWidgetItem, item_type: str):
        """根据项目类型设置颜色"""
        colors = {
            'unit_project': QColor("#1890ff"),  # 蓝色 - 单位工程
            'single_project': QColor("#52c41a"),  # 绿色 - 单项工程
            'division': QColor("#faad14"),  # 橙色 - 分部工程
            'bill_item': QColor("#722ed1"),  # 紫色 - 清单项
            'quota_item': QColor("#000000"),  # 黑色 - 定额项目
        }

        color = colors.get(item_type, QColor("#000000"))

        for col in range(13):
            tree_item.setForeground(col, color)

        # 单位工程和单项工程使用粗体
        if item_type in ['unit_project', 'single_project']:
            font = QFont("Microsoft YaHei", 10, QFont.Bold)
            for col in range(13):
                tree_item.setFont(col, font)

    def calculate_total(self):
        """计算总价"""
        total = 0.0

        for i in range(self.summary_tree.topLevelItemCount()):
            top_item = self.summary_tree.topLevelItem(i)
            item_data = top_item.data(0, Qt.UserRole)
            if item_data:
                # 转换 Decimal 为 float
                price = item_data.get('comprehensive_price', 0)
                if price is not None:
                    total += float(price)

        self.total_label.setText(f"¥ {total:,.2f}")

    def refresh_data(self):
        """刷新数据"""
        if self.current_bidding_id:
            self.set_status("正在刷新...", "loading")
            self.load_data()
            self.set_status("刷新完成", "success", 2000)

    def expand_all(self):
        """展开全部"""
        self.summary_tree.expandAll()

    def collapse_all(self):
        """折叠全部"""
        self.summary_tree.collapseAll()

    def show_context_menu(self, position):
        """显示右键菜单"""
        menu = QMenu(self)

        # 跳转到明细
        goto_detail_action = QAction("📋 查看明细", self)
        goto_detail_action.triggered.connect(self.on_goto_detail)
        menu.addAction(goto_detail_action)

        menu.addSeparator()

        # 展开/折叠
        expand_action = QAction("📂 展开全部", self)
        expand_action.triggered.connect(self.expand_all)
        menu.addAction(expand_action)

        collapse_action = QAction("📁 折叠全部", self)
        collapse_action.triggered.connect(self.collapse_all)
        menu.addAction(collapse_action)

        menu.exec(self.summary_tree.viewport().mapToGlobal(position))

    def on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        """双击跳转到明细"""
        self.on_goto_detail()

    def on_goto_detail(self):
        """跳转到明细页签"""
        if not self.current_bidding_id:
            MessageDialog.warning(self, "提示", "请先选择投标项目")
            return

        current_item = self.summary_tree.currentItem()
        if not current_item:
            MessageDialog.warning(self, "提示", "请先选择一个项目")
            return

        item_data = current_item.data(0, Qt.UserRole)
        if not item_data:
            return

        # 切换到明细页签
        if hasattr(self.parent_page, 'switch_to_new_detail_tab'):
            self.parent_page.switch_to_new_detail_tab(
                self.current_bidding_id,
                self.current_bidding_code,
                self.current_bidding_name,
                item_data.get('name', ''),
                item_data
            )

    def on_bidding_selected(self, bidding_id: int, bidding_code: str = None):
        """从父页面接收选中的投标"""
        if bidding_id:
            self.load_bidding_combo()
            self.current_bidding_id = bidding_id
            self.current_bidding_code = bidding_code or ""

            if self.bidding_manager:
                bidding = self.bidding_manager.get_bidding(bidding_id)
                if bidding:
                    self.current_bidding_name = bidding.bidding_name

            # 在下拉框中选中
            for i in range(self.bidding_combo.count()):
                if self.bidding_combo.itemData(i) == bidding_id:
                    self.bidding_combo.setCurrentIndex(i)
                    break

            # 更新Excel文件选择器目录
            excel_dir = self.get_excel_directory()
            if hasattr(self, 'excel_selector') and self.excel_selector:
                self.excel_selector.set_directory(excel_dir)

            # 加载数据
            self.load_version_combo()
            self.load_data()

    def set_locked_bidding(self, bidding_id: int, bidding_info: str):
        """设置锁定的投标"""
        self.locked_bidding_id = bidding_id
        self.locked_bidding_info = bidding_info
        self.is_locked = True
        self._update_lock_ui()
        self.set_status(f"已锁定投标: {bidding_info}", "success", 3000)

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

    def on_import_excel(self):
        """导入Excel"""
        if not self.current_bidding_id:
            MessageDialog.warning(self, "提示", "请先选择投标")
            return

        excel_path = self.excel_selector.get_selected_file()
        if not excel_path:
            MessageDialog.warning(self, "提示", "请先选择Excel文件")
            return

        # 打开导入对话框
        dialog = ExcelImportDialog(excel_path, self.current_bidding_name, self)
        if dialog.exec() == QDialog.Accepted:
            imported_data = dialog.get_imported_data()
            if imported_data:
                self.build_tree_from_imported_data(imported_data)
                MessageDialog.information(self, "成功", f"成功导入 {len(imported_data)} 条数据")

    def build_tree_from_imported_data(self, data: List[Dict]):
        """从导入的数据构建树形结构并保存到数据库"""
        if not self.current_bidding_id or not self.detail_db:
            return

        if not data:
            return

        # 清空现有数据（可选，根据需求决定）
        # 这里选择追加导入的数据

        # 创建单位工程作为根节点
        unit_project_id = self.detail_db.create_detail_item(
            bidding_id=self.current_bidding_id,
            item_type='unit_project',
            name=self.current_bidding_name or "投标汇总",
            sequence="1",
            version_code=self.current_version
        )

        # 使用栈来构建层级结构
        # 栈中存储 (层级, 数据库ID)
        stack = [(0, unit_project_id)]

        for item_data in data:
            level = item_data.get('level', 2)
            sequence = str(item_data.get('sequence', ''))
            name = str(item_data.get('name', ''))

            # 确定项目类型
            if level == 1:
                item_type = 'unit_project'
            elif level == 2:
                item_type = 'single_project'
            elif level == 3:
                item_type = 'division'
            else:
                item_type = 'bill_item'

            # 找到正确的父节点
            while stack and stack[-1][0] >= level:
                stack.pop()

            parent_id = stack[-1][1] if stack else unit_project_id

            # 创建项目
            new_id = self.detail_db.create_detail_item(
                bidding_id=self.current_bidding_id,
                item_type=item_type,
                name=name,
                parent_id=parent_id,
                sequence=sequence,
                quantity=item_data.get('quantity', 0),
                labor_price=item_data.get('labor_price', 0),
                main_material_price=item_data.get('main_material_price', 0),
                aux_material_price=item_data.get('aux_material_price', 0),
                machinery_price=item_data.get('machinery_price', 0),
                other_price=item_data.get('other_price', 0),
                comprehensive_price=item_data.get('comprehensive_price', 0),
                version_code=self.current_version
            )

            # 将当前节点加入栈
            stack.append((level, new_id))

        # 刷新显示
        self.load_data()
        MessageDialog.information(self, "成功", f"成功导入并保存 {len(data)} 条数据")

    def on_save(self):
        """保存数据"""
        if not self.current_bidding_id:
            MessageDialog.warning(self, "提示", "请先选择投标")
            return

        # 数据已经实时保存到数据库，这里只是提示
        self.load_data()
        self.calculate_total()
        MessageDialog.information(self, "成功", "数据已保存")
