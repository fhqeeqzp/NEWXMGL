"""
造价管理Tab页面
集成新的工程造价编辑器
"""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QTextEdit
from PySide6.QtCore import Qt

from .cost_editor_widget import CostEditorWidget
from ..data.cost_database import CostDatabase


class CostTab(QWidget):
    """造价管理Tab"""

    def __init__(self, db_manager, bidding_id: int, parent=None):
        super().__init__(parent)
        self.db_manager = db_manager
        self.bidding_id = bidding_id
        self.cost_db = CostDatabase(db_manager)
        self._setup_ui()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # 检查数据库连接
        if not self.db_manager:
            self._show_error("数据库管理器未初始化")
            return

        # 初始化数据库表
        try:
            success = self.cost_db.init_tables()
            if success:
                # 创建造价编辑器
                self.editor = CostEditorWidget(self.cost_db, self.bidding_id, self)
                layout.addWidget(self.editor)
            else:
                self._show_error("数据库表初始化失败\n\n可能原因：\n1. 数据库连接失败\n2. 权限不足\n3. SQL语法错误")
        except Exception as e:
            import traceback
            error_msg = f"初始化异常: {str(e)}\n\n详细错误:\n{traceback.format_exc()}"
            self._show_error(error_msg)

    def _show_error(self, message: str):
        """显示错误信息"""
        # 清除现有内容
        while self.layout().count():
            item = self.layout().takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        layout = self.layout() or QVBoxLayout(self)
        if not self.layout():
            self.setLayout(layout)

        # 错误标题
        error_title = QLabel("❌ 数据库初始化失败")
        error_title.setAlignment(Qt.AlignCenter)
        error_title.setStyleSheet("color: red; font-size: 18px; font-weight: bold;")
        layout.addWidget(error_title)

        # 错误详情
        error_text = QTextEdit()
        error_text.setPlainText(message)
        error_text.setReadOnly(True)
        error_text.setStyleSheet("background-color: #fff2f0; border: 1px solid #ffccc7;")
        layout.addWidget(error_text)

        # 重试按钮
        retry_btn = QPushButton("🔄 重试")
        retry_btn.setStyleSheet("""
            QPushButton {
                background-color: #1890ff;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 4px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #40a9ff;
            }
        """)
        retry_btn.clicked.connect(self._retry_init)
        layout.addWidget(retry_btn)

    def _retry_init(self):
        """重试初始化"""
        # 清除布局
        while self.layout().count():
            item = self.layout().takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # 重新设置UI
        self._setup_ui()

    def refresh(self):
        """刷新数据"""
        if hasattr(self, 'editor'):
            self.editor.refresh()
