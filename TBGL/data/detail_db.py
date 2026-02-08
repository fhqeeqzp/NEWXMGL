"""
投标明细数据库操作类
负责投标明细数据的持久化操作
"""
from typing import List, Optional, Dict, Any
from datetime import datetime

from .detail_model import BiddingDetail, DetailItem


class DetailDatabase:
    """投标明细数据库操作类"""
    
    def __init__(self, db_manager=None):
        self.db = db_manager
    
    def init_tables(self) -> bool:
        """初始化明细表结构"""
        if not self.db:
            return False
        
        try:
            # 创建投标明细主表
            sql_detail = """
            CREATE TABLE IF NOT EXISTS bidding_details (
                id INT AUTO_INCREMENT PRIMARY KEY,
                bidding_id INT NOT NULL COMMENT '投标ID',
                summary_id INT COMMENT '关联的汇总表版本ID',
                summary_item_id INT COMMENT '关联的汇总项ID',
                summary_item_name VARCHAR(500) COMMENT '关联的汇总项名称',
                version VARCHAR(20) DEFAULT 'V1.0' COMMENT '版本号',
                profit_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '利润费率(%)',
                management_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '管理费费率(%)',
                tax_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '税金费率(%)',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                created_by VARCHAR(100) COMMENT '创建人',
                remark TEXT COMMENT '备注',
                FOREIGN KEY (bidding_id) REFERENCES biddings(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='投标明细表'
            """
            self.db.execute_update(sql_detail)
            
            # 创建投标明细项目表
            sql_items = """
            CREATE TABLE IF NOT EXISTS bidding_detail_items (
                id INT AUTO_INCREMENT PRIMARY KEY,
                detail_id INT NOT NULL COMMENT '明细表ID',
                parent_id INT DEFAULT NULL COMMENT '父节点ID',
                sequence VARCHAR(50) COMMENT '序号',
                name VARCHAR(500) COMMENT '分部分项工程名称',
                description VARCHAR(1000) COMMENT '项目特征描述',
                unit VARCHAR(50) COMMENT '单位',
                quantity DECIMAL(15, 4) DEFAULT 0 COMMENT '工程量',
                unit_price DECIMAL(15, 2) DEFAULT 0 COMMENT '综合单价',
                total_price DECIMAL(15, 2) DEFAULT 0 COMMENT '合价',
                labor_price DECIMAL(15, 2) DEFAULT 0 COMMENT '人工单价',
                main_material_price DECIMAL(15, 2) DEFAULT 0 COMMENT '主材单价',
                main_material_loss_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '主材损耗率(%)',
                aux_material_price DECIMAL(15, 2) DEFAULT 0 COMMENT '辅材单价',
                machinery_price DECIMAL(15, 2) DEFAULT 0 COMMENT '机械单价',
                other_price DECIMAL(15, 2) DEFAULT 0 COMMENT '其他单价',
                labor_total DECIMAL(15, 2) DEFAULT 0 COMMENT '人工合价',
                material_total DECIMAL(15, 2) DEFAULT 0 COMMENT '主材合价',
                auxiliary_total DECIMAL(15, 2) DEFAULT 0 COMMENT '辅材合价',
                machine_total DECIMAL(15, 2) DEFAULT 0 COMMENT '机械合价',
                other_total DECIMAL(15, 2) DEFAULT 0 COMMENT '其他合价',
                profit_total DECIMAL(15, 2) DEFAULT 0 COMMENT '利润合价',
                management_total DECIMAL(15, 2) DEFAULT 0 COMMENT '管理费合计',
                tax_total DECIMAL(15, 2) DEFAULT 0 COMMENT '税金合价',
                comprehensive_total DECIMAL(15, 2) DEFAULT 0 COMMENT '综合合价',
                full_cost_unit_price DECIMAL(15, 2) DEFAULT 0 COMMENT '全费用综合单价',
                profit_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '利润费率(%)',
                management_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '管理费费率(%)',
                tax_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '税金费率(%)',
                remark VARCHAR(500) COMMENT '备注',
                sort_order INT DEFAULT 0 COMMENT '排序顺序',
                FOREIGN KEY (detail_id) REFERENCES bidding_details(id) ON DELETE CASCADE,
                FOREIGN KEY (parent_id) REFERENCES bidding_detail_items(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='投标明细项目表'
            """
            self.db.execute_update(sql_items)
            
            # 检查并添加缺失的字段
            self._check_and_add_missing_columns()
            
            return True
        except Exception as e:
            print(f"创建明细表失败: {e}")
            return False
    
    def _check_and_add_missing_columns(self):
        """检查并添加缺失的数据库字段"""
        try:
            # 检查 bidding_detail_items 表是否有 specification 字段
            check_sql = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_detail_items'
            AND column_name = 'specification'
            AND table_schema = DATABASE()
            """
            result = self.db.execute_query(check_sql)

            if result and result[0]['count'] == 0:
                # 添加 specification 字段
                alter_sql = """
                ALTER TABLE bidding_detail_items
                ADD COLUMN specification VARCHAR(500) COMMENT '规格型号' AFTER name
                """
                self.db.execute_update(alter_sql)
                print("✓ 自动添加字段: bidding_detail_items.specification")

            # 检查 bidding_details 表是否有 summary_id 字段
            check_sql2 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_details'
            AND column_name = 'summary_id'
            AND table_schema = DATABASE()
            """
            result2 = self.db.execute_query(check_sql2)

            if result2 and result2[0]['count'] == 0:
                # 添加 summary_id 字段
                alter_sql2 = """
                ALTER TABLE bidding_details
                ADD COLUMN summary_id INT COMMENT '关联的汇总表版本ID' AFTER bidding_id
                """
                self.db.execute_update(alter_sql2)
                print("✓ 自动添加字段: bidding_details.summary_id")

            # 检查 bidding_details 表是否有 summary_item_name 字段
            check_sql3 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_details'
            AND column_name = 'summary_item_name'
            AND table_schema = DATABASE()
            """
            result3 = self.db.execute_query(check_sql3)

            if result3 and result3[0]['count'] == 0:
                # 添加 summary_item_name 字段
                alter_sql3 = """
                ALTER TABLE bidding_details
                ADD COLUMN summary_item_name VARCHAR(500) COMMENT '关联的汇总项名称' AFTER summary_item_id
                """
                self.db.execute_update(alter_sql3)
                print("✓ 自动添加字段: bidding_details.summary_item_name")

            # 检查 bidding_detail_items 表是否有 profit_total 字段
            check_sql4 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_detail_items'
            AND column_name = 'profit_total'
            AND table_schema = DATABASE()
            """
            result4 = self.db.execute_query(check_sql4)

            if result4 and result4[0]['count'] == 0:
                # 添加 profit_total 字段
                alter_sql4 = """
                ALTER TABLE bidding_detail_items
                ADD COLUMN profit_total DECIMAL(15, 2) DEFAULT 0 COMMENT '利润合价' AFTER other_total
                """
                self.db.execute_update(alter_sql4)
                print("✓ 自动添加字段: bidding_detail_items.profit_total")

            # 检查 bidding_detail_items 表是否有 full_cost_unit_price 字段
            check_sql5 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_detail_items'
            AND column_name = 'full_cost_unit_price'
            AND table_schema = DATABASE()
            """
            result5 = self.db.execute_query(check_sql5)

            if result5 and result5[0]['count'] == 0:
                # 添加 full_cost_unit_price 字段
                alter_sql5 = """
                ALTER TABLE bidding_detail_items
                ADD COLUMN full_cost_unit_price DECIMAL(15, 2) DEFAULT 0 COMMENT '全费用综合单价' AFTER comprehensive_total
                """
                self.db.execute_update(alter_sql5)
                print("✓ 自动添加字段: bidding_detail_items.full_cost_unit_price")

            # 检查 bidding_detail_items 表是否有 profit_rate 字段
            check_sql6 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_detail_items'
            AND column_name = 'profit_rate'
            AND table_schema = DATABASE()
            """
            result6 = self.db.execute_query(check_sql6)

            if result6 and result6[0]['count'] == 0:
                # 添加 profit_rate 字段
                alter_sql6 = """
                ALTER TABLE bidding_detail_items
                ADD COLUMN profit_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '利润费率(%)' AFTER full_cost_unit_price
                """
                self.db.execute_update(alter_sql6)
                print("✓ 自动添加字段: bidding_detail_items.profit_rate")

            # 检查 bidding_detail_items 表是否有 management_rate 字段
            check_sql7 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_detail_items'
            AND column_name = 'management_rate'
            AND table_schema = DATABASE()
            """
            result7 = self.db.execute_query(check_sql7)

            if result7 and result7[0]['count'] == 0:
                # 添加 management_rate 字段
                alter_sql7 = """
                ALTER TABLE bidding_detail_items
                ADD COLUMN management_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '管理费费率(%)' AFTER profit_rate
                """
                self.db.execute_update(alter_sql7)
                print("✓ 自动添加字段: bidding_detail_items.management_rate")

            # 检查 bidding_detail_items 表是否有 tax_rate 字段
            check_sql8 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_detail_items'
            AND column_name = 'tax_rate'
            AND table_schema = DATABASE()
            """
            result8 = self.db.execute_query(check_sql8)

            if result8 and result8[0]['count'] == 0:
                # 添加 tax_rate 字段
                alter_sql8 = """
                ALTER TABLE bidding_detail_items
                ADD COLUMN tax_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '税金费率(%)' AFTER management_rate
                """
                self.db.execute_update(alter_sql8)
                print("✓ 自动添加字段: bidding_detail_items.tax_rate")

            # 检查 bidding_details 表是否有 profit_rate 字段
            check_sql9 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_details'
            AND column_name = 'profit_rate'
            AND table_schema = DATABASE()
            """
            result9 = self.db.execute_query(check_sql9)

            if result9 and result9[0]['count'] == 0:
                # 添加 profit_rate 字段
                alter_sql9 = """
                ALTER TABLE bidding_details
                ADD COLUMN profit_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '利润费率(%)' AFTER version
                """
                self.db.execute_update(alter_sql9)
                print("✓ 自动添加字段: bidding_details.profit_rate")

            # 检查 bidding_details 表是否有 management_rate 字段
            check_sql10 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_details'
            AND column_name = 'management_rate'
            AND table_schema = DATABASE()
            """
            result10 = self.db.execute_query(check_sql10)

            if result10 and result10[0]['count'] == 0:
                # 添加 management_rate 字段
                alter_sql10 = """
                ALTER TABLE bidding_details
                ADD COLUMN management_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '管理费费率(%)' AFTER profit_rate
                """
                self.db.execute_update(alter_sql10)
                print("✓ 自动添加字段: bidding_details.management_rate")

            # 检查 bidding_details 表是否有 tax_rate 字段
            check_sql11 = """
            SELECT COUNT(*) as count
            FROM information_schema.columns
            WHERE table_name = 'bidding_details'
            AND column_name = 'tax_rate'
            AND table_schema = DATABASE()
            """
            result11 = self.db.execute_query(check_sql11)

            if result11 and result11[0]['count'] == 0:
                # 添加 tax_rate 字段
                alter_sql11 = """
                ALTER TABLE bidding_details
                ADD COLUMN tax_rate DECIMAL(5, 2) DEFAULT 0 COMMENT '税金费率(%)' AFTER management_rate
                """
                self.db.execute_update(alter_sql11)
                print("✓ 自动添加字段: bidding_details.tax_rate")

        except Exception as e:
            print(f"检查/添加字段失败: {e}")

        # 创建触发器：自动计算各项合价
        self._create_calculation_triggers()

    def _create_calculation_triggers(self):
        """创建自动计算触发器"""
        try:
            # 删除已存在的触发器
            self.db.execute_update("DROP TRIGGER IF EXISTS trg_calc_item_totals")
            self.db.execute_update("DROP TRIGGER IF EXISTS trg_calc_item_totals_update")

            # 创建 INSERT 触发器
            sql_trigger_insert = """
            CREATE TRIGGER trg_calc_item_totals
            BEFORE INSERT ON bidding_detail_items
            FOR EACH ROW
            BEGIN
                -- 获取父表的费率
                DECLARE v_profit_rate DECIMAL(5,2);
                DECLARE v_management_rate DECIMAL(5,2);
                DECLARE v_tax_rate DECIMAL(5,2);

                SELECT profit_rate, management_rate, tax_rate
                INTO v_profit_rate, v_management_rate, v_tax_rate
                FROM bidding_details
                WHERE id = NEW.detail_id;

                -- 基本合价计算
                SET NEW.total_price = NEW.quantity * NEW.unit_price;
                SET NEW.labor_total = NEW.quantity * NEW.labor_price;
                SET NEW.material_total = NEW.quantity * NEW.main_material_price;
                SET NEW.auxiliary_total = NEW.quantity * NEW.aux_material_price;
                SET NEW.machine_total = NEW.quantity * NEW.machinery_price;
                SET NEW.other_total = NEW.quantity * NEW.other_price;

                -- 费率计算（如果子节点没有设置费率，使用父表费率）
                IF NEW.profit_rate IS NULL OR NEW.profit_rate = 0 THEN
                    SET NEW.profit_rate = IFNULL(v_profit_rate, 0);
                END IF;
                IF NEW.management_rate IS NULL OR NEW.management_rate = 0 THEN
                    SET NEW.management_rate = IFNULL(v_management_rate, 0);
                END IF;
                IF NEW.tax_rate IS NULL OR NEW.tax_rate = 0 THEN
                    SET NEW.tax_rate = IFNULL(v_tax_rate, 0);
                END IF;

                -- 利润、管理费、税金计算
                SET NEW.profit_total = NEW.total_price * (NEW.profit_rate / 100);
                SET NEW.management_total = (NEW.total_price + NEW.profit_total) * (NEW.management_rate / 100);
                SET NEW.tax_total = (NEW.total_price + NEW.profit_total + NEW.management_total) * (NEW.tax_rate / 100);

                -- 综合合价
                SET NEW.comprehensive_total = NEW.total_price + NEW.profit_total + NEW.management_total + NEW.tax_total;

                -- 全费用综合单价
                IF NEW.quantity > 0 THEN
                    SET NEW.full_cost_unit_price = NEW.comprehensive_total / NEW.quantity;
                ELSE
                    SET NEW.full_cost_unit_price = 0;
                END IF;
            END
            """
            self.db.execute_update(sql_trigger_insert)
            print("✓ 创建触发器: trg_calc_item_totals (INSERT)")

            # 创建 UPDATE 触发器
            sql_trigger_update = """
            CREATE TRIGGER trg_calc_item_totals_update
            BEFORE UPDATE ON bidding_detail_items
            FOR EACH ROW
            BEGIN
                -- 获取父表的费率
                DECLARE v_profit_rate DECIMAL(5,2);
                DECLARE v_management_rate DECIMAL(5,2);
                DECLARE v_tax_rate DECIMAL(5,2);

                SELECT profit_rate, management_rate, tax_rate
                INTO v_profit_rate, v_management_rate, v_tax_rate
                FROM bidding_details
                WHERE id = NEW.detail_id;

                -- 基本合价计算
                SET NEW.total_price = NEW.quantity * NEW.unit_price;
                SET NEW.labor_total = NEW.quantity * NEW.labor_price;
                SET NEW.material_total = NEW.quantity * NEW.main_material_price;
                SET NEW.auxiliary_total = NEW.quantity * NEW.aux_material_price;
                SET NEW.machine_total = NEW.quantity * NEW.machinery_price;
                SET NEW.other_total = NEW.quantity * NEW.other_price;

                -- 费率计算（如果子节点没有设置费率，使用父表费率）
                IF NEW.profit_rate IS NULL OR NEW.profit_rate = 0 THEN
                    SET NEW.profit_rate = IFNULL(v_profit_rate, 0);
                END IF;
                IF NEW.management_rate IS NULL OR NEW.management_rate = 0 THEN
                    SET NEW.management_rate = IFNULL(v_management_rate, 0);
                END IF;
                IF NEW.tax_rate IS NULL OR NEW.tax_rate = 0 THEN
                    SET NEW.tax_rate = IFNULL(v_tax_rate, 0);
                END IF;

                -- 利润、管理费、税金计算
                SET NEW.profit_total = NEW.total_price * (NEW.profit_rate / 100);
                SET NEW.management_total = (NEW.total_price + NEW.profit_total) * (NEW.management_rate / 100);
                SET NEW.tax_total = (NEW.total_price + NEW.profit_total + NEW.management_total) * (NEW.tax_rate / 100);

                -- 综合合价
                SET NEW.comprehensive_total = NEW.total_price + NEW.profit_total + NEW.management_total + NEW.tax_total;

                -- 全费用综合单价
                IF NEW.quantity > 0 THEN
                    SET NEW.full_cost_unit_price = NEW.comprehensive_total / NEW.quantity;
                ELSE
                    SET NEW.full_cost_unit_price = 0;
                END IF;
            END
            """
            self.db.execute_update(sql_trigger_update)
            print("✓ 创建触发器: trg_calc_item_totals_update (UPDATE)")

        except Exception as e:
            print(f"创建触发器失败: {e}")

    def insert(self, detail: BiddingDetail) -> BiddingDetail:
        """插入明细主表记录"""
        sql = """
        INSERT INTO bidding_details
        (bidding_id, summary_id, summary_item_id, summary_item_name, version, profit_rate, management_rate, tax_rate, created_by, remark)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            detail.bidding_id,
            detail.summary_id if detail.summary_id else None,
            detail.summary_item_id if detail.summary_item_id else None,
            detail.summary_item_name if detail.summary_item_name else '',
            detail.version,
            detail.profit_rate,
            detail.management_rate,
            detail.tax_rate,
            detail.created_by,
            detail.remark
        )
        self.db.execute_update(sql, params)

        # 获取新插入的ID
        result = self.db.execute_query("SELECT LAST_INSERT_ID() as id")
        if result:
            detail.id = result[0]['id']

        return detail

    def update(self, detail: BiddingDetail) -> BiddingDetail:
        """更新明细主表记录"""
        sql = """
        UPDATE bidding_details
        SET summary_id = %s, summary_item_id = %s, summary_item_name = %s, version = %s, 
            profit_rate = %s, management_rate = %s, tax_rate = %s, remark = %s, updated_at = NOW()
        WHERE id = %s
        """
        params = (
            detail.summary_id if detail.summary_id else None,
            detail.summary_item_id if detail.summary_item_id else None,
            detail.summary_item_name if detail.summary_item_name else '',
            detail.version,
            detail.profit_rate,
            detail.management_rate,
            detail.tax_rate,
            detail.remark,
            detail.id
        )
        self.db.execute_update(sql, params)
        return detail

    def delete(self, detail_id: int) -> bool:
        """删除明细记录（级联删除明细项目）"""
        try:
            self.db.execute_update(
                "DELETE FROM bidding_details WHERE id = %s",
                (detail_id,)
            )
            return True
        except Exception as e:
            print(f"删除明细失败: {e}")
            return False
    
    def get_by_id(self, detail_id: int) -> Optional[BiddingDetail]:
        """根据ID获取明细记录"""
        sql = "SELECT * FROM bidding_details WHERE id = %s"
        result = self.db.execute_query(sql, (detail_id,))
        
        if not result:
            return None
        
        row = result[0]
        detail = BiddingDetail(
            id=row['id'],
            bidding_id=row['bidding_id'],
            summary_item_id=row['summary_item_id'] or 0,
            version=row['version'],
            profit_rate=float(row.get('profit_rate') or 0),
            management_rate=float(row.get('management_rate') or 0),
            tax_rate=float(row.get('tax_rate') or 0),
            created_at=row['created_at'],
            updated_at=row['updated_at'],
            created_by=row['created_by'] or '',
            remark=row['remark'] or ''
        )
        
        # 加载明细项目
        detail.items = self.get_items(detail_id)
        return detail
    
    def get_by_summary_item(self, bidding_id: int, summary_item_id: int,
                           version: str = None) -> Optional[BiddingDetail]:
        """根据汇总项ID获取明细记录（首先尝试ID，然后尝试名称）"""
        # 首先尝试使用ID查询
        if version:
            sql = """
            SELECT * FROM bidding_details
            WHERE bidding_id = %s AND summary_item_id = %s AND version = %s
            ORDER BY created_at DESC LIMIT 1
            """
            params = (bidding_id, summary_item_id, version)
        else:
            sql = """
            SELECT * FROM bidding_details
            WHERE bidding_id = %s AND summary_item_id = %s
            ORDER BY created_at DESC LIMIT 1
            """
            params = (bidding_id, summary_item_id)

        result = self.db.execute_query(sql, params)
        print(f"[get_by_summary_item] 使用ID查询: bidding_id={bidding_id}, summary_item_id={summary_item_id}, 结果={len(result) if result else 0}条")

        if result:
            row = result[0]
            detail = BiddingDetail(
                id=row['id'],
                bidding_id=row['bidding_id'],
                summary_item_id=row['summary_item_id'] or 0,
                version=row['version'],
                profit_rate=float(row.get('profit_rate') or 0),
                management_rate=float(row.get('management_rate') or 0),
                tax_rate=float(row.get('tax_rate') or 0),
                created_at=row['created_at'],
                updated_at=row['updated_at'],
                created_by=row['created_by'] or '',
                remark=row['remark'] or ''
            )
            # 加载明细项目
            detail.items = self.get_items(detail.id)
            return detail

        return None

    def get_by_summary_item_name(self, bidding_id: int, summary_item_name: str,
                                  summary_id: int = None, version: str = None) -> Optional[BiddingDetail]:
        """根据汇总项名称获取明细记录（使用summary_id + summary_item_name）"""
        # 优先使用 summary_id + summary_item_name 查询
        if summary_id:
            sql = """
            SELECT * FROM bidding_details
            WHERE summary_id = %s AND summary_item_name = %s
            ORDER BY created_at DESC LIMIT 1
            """
            params = (summary_id, summary_item_name)
        elif version:
            sql = """
            SELECT * FROM bidding_details
            WHERE bidding_id = %s AND summary_item_name = %s AND version = %s
            ORDER BY created_at DESC LIMIT 1
            """
            params = (bidding_id, summary_item_name, version)
        else:
            sql = """
            SELECT * FROM bidding_details
            WHERE bidding_id = %s AND summary_item_name = %s
            ORDER BY created_at DESC LIMIT 1
            """
            params = (bidding_id, summary_item_name)

        result = self.db.execute_query(sql, params)
        print(f"[get_by_summary_item_name] SQL查询: summary_id={summary_id}, name={summary_item_name}, 结果={len(result) if result else 0}条")

        if not result:
            return None

        row = result[0]
        detail = BiddingDetail(
            id=row['id'],
            bidding_id=row['bidding_id'],
            summary_id=row.get('summary_id', 0),
            summary_item_id=row['summary_item_id'] or 0,
            summary_item_name=row.get('summary_item_name', ''),
            version=row['version'],
            profit_rate=float(row.get('profit_rate') or 0),
            management_rate=float(row.get('management_rate') or 0),
            tax_rate=float(row.get('tax_rate') or 0),
            created_at=row['created_at'],
            updated_at=row['updated_at'],
            created_by=row['created_by'] or '',
            remark=row['remark'] or ''
        )

        # 加载明细项目
        detail.items = self.get_items(detail.id)
        return detail

    def get_items(self, detail_id: int) -> List[DetailItem]:
        """获取明细项目列表"""
        sql = """
        SELECT * FROM bidding_detail_items 
        WHERE detail_id = %s 
        ORDER BY sort_order
        """
        result = self.db.execute_query(sql, (detail_id,))
        
        items = []
        for row in result:
            item = DetailItem(
                id=row['id'],
                detail_id=row['detail_id'],
                parent_id=row['parent_id'],
                sequence=row['sequence'] or '',
                name=row['name'] or '',
                specification=row.get('specification') or '',
                description=row['description'] or '',
                unit=row['unit'] or '',
                quantity=float(row['quantity'] or 0),
                unit_price=float(row['unit_price'] or 0),
                total_price=float(row['total_price'] or 0),
                labor_price=float(row['labor_price'] or 0),
                main_material_price=float(row['main_material_price'] or 0),
                main_material_loss_rate=float(row['main_material_loss_rate'] or 0),
                aux_material_price=float(row['aux_material_price'] or 0),
                machinery_price=float(row['machinery_price'] or 0),
                other_price=float(row['other_price'] or 0),
                labor_total=float(row['labor_total'] or 0),
                material_total=float(row['material_total'] or 0),
                auxiliary_total=float(row['auxiliary_total'] or 0),
                machine_total=float(row['machine_total'] or 0),
                other_total=float(row['other_total'] or 0),
                profit_total=float(row.get('profit_total') or 0),
                management_total=float(row['management_total'] or 0),
                tax_total=float(row['tax_total'] or 0),
                comprehensive_total=float(row['comprehensive_total'] or 0),
                full_cost_unit_price=float(row.get('full_cost_unit_price') or 0),
                profit_rate=float(row.get('profit_rate') or 0),
                management_rate=float(row.get('management_rate') or 0),
                tax_rate=float(row.get('tax_rate') or 0),
                remark=row['remark'] or '',
                sort_order=row['sort_order'] or 0
            )
            items.append(item)
        
        # 构建树形结构
        detail = BiddingDetail()
        detail.build_tree(items)
        return detail.items
    
    def insert_item(self, item: DetailItem) -> DetailItem:
        """插入明细项目 - 数据库触发器自动计算各项合价"""
        sql = """
        INSERT INTO bidding_detail_items
        (detail_id, parent_id, sequence, name, specification, description, unit, quantity,
         unit_price, labor_price, main_material_price, main_material_loss_rate,
         aux_material_price, machinery_price, other_price, remark, sort_order)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            item.detail_id,
            item.parent_id,
            item.sequence,
            item.name,
            item.specification,
            item.description,
            item.unit,
            item.quantity,
            item.unit_price,
            item.labor_price,
            item.main_material_price,
            item.main_material_loss_rate,
            item.aux_material_price,
            item.machinery_price,
            item.other_price,
            item.remark,
            item.sort_order
        )
        self.db.execute_update(sql, params)

        # 获取新插入的ID
        result = self.db.execute_query("SELECT LAST_INSERT_ID() as id")
        if result:
            item.id = result[0]['id']

            # 重新查询获取数据库计算后的完整数据
            updated_item = self.get_item_by_id(item.id)
            if updated_item:
                # 更新传入的item对象
                item.total_price = updated_item.total_price
                item.labor_total = updated_item.labor_total
                item.material_total = updated_item.material_total
                item.auxiliary_total = updated_item.auxiliary_total
                item.machine_total = updated_item.machine_total
                item.other_total = updated_item.other_total
                item.profit_total = updated_item.profit_total
                item.management_total = updated_item.management_total
                item.tax_total = updated_item.tax_total
                item.comprehensive_total = updated_item.comprehensive_total
                item.full_cost_unit_price = updated_item.full_cost_unit_price
                item.profit_rate = updated_item.profit_rate
                item.management_rate = updated_item.management_rate
                item.tax_rate = updated_item.tax_rate

        return item

    def get_item_by_id(self, item_id: int) -> Optional[DetailItem]:
        """根据ID获取明细项目"""
        sql = "SELECT * FROM bidding_detail_items WHERE id = %s"
        result = self.db.execute_query(sql, (item_id,))

        if not result:
            return None

        row = result[0]
        return DetailItem(
            id=row['id'],
            detail_id=row['detail_id'],
            parent_id=row['parent_id'],
            sequence=row['sequence'] or '',
            name=row['name'] or '',
            specification=row.get('specification') or '',
            description=row['description'] or '',
            unit=row['unit'] or '',
            quantity=float(row['quantity'] or 0),
            unit_price=float(row['unit_price'] or 0),
            total_price=float(row['total_price'] or 0),
            labor_price=float(row['labor_price'] or 0),
            main_material_price=float(row['main_material_price'] or 0),
            main_material_loss_rate=float(row['main_material_loss_rate'] or 0),
            aux_material_price=float(row['aux_material_price'] or 0),
            machinery_price=float(row['machinery_price'] or 0),
            other_price=float(row['other_price'] or 0),
            labor_total=float(row['labor_total'] or 0),
            material_total=float(row['material_total'] or 0),
            auxiliary_total=float(row['auxiliary_total'] or 0),
            machine_total=float(row['machine_total'] or 0),
            other_total=float(row['other_total'] or 0),
            profit_total=float(row.get('profit_total') or 0),
            management_total=float(row['management_total'] or 0),
            tax_total=float(row['tax_total'] or 0),
            comprehensive_total=float(row['comprehensive_total'] or 0),
            full_cost_unit_price=float(row.get('full_cost_unit_price') or 0),
            profit_rate=float(row.get('profit_rate') or 0),
            management_rate=float(row.get('management_rate') or 0),
            tax_rate=float(row.get('tax_rate') or 0),
            remark=row['remark'] or '',
            sort_order=row['sort_order'] or 0
        )

    def update_item(self, item: DetailItem) -> DetailItem:
        """更新明细项目 - 数据库触发器自动重新计算各项合价"""
        sql = """
        UPDATE bidding_detail_items
        SET sequence = %s, name = %s, specification = %s, description = %s, unit = %s, quantity = %s,
            unit_price = %s, labor_price = %s, main_material_price = %s,
            main_material_loss_rate = %s, aux_material_price = %s, machinery_price = %s,
            other_price = %s, remark = %s, sort_order = %s
        WHERE id = %s
        """
        params = (
            item.sequence, item.name, item.specification, item.description, item.unit, item.quantity,
            item.unit_price, item.labor_price, item.main_material_price,
            item.main_material_loss_rate, item.aux_material_price, item.machinery_price,
            item.other_price, item.remark, item.sort_order, item.id
        )
        self.db.execute_update(sql, params)

        # 重新查询获取数据库计算后的完整数据
        updated_item = self.get_item_by_id(item.id)
        if updated_item:
            # 更新传入的item对象
            item.total_price = updated_item.total_price
            item.labor_total = updated_item.labor_total
            item.material_total = updated_item.material_total
            item.auxiliary_total = updated_item.auxiliary_total
            item.machine_total = updated_item.machine_total
            item.other_total = updated_item.other_total
            item.profit_total = updated_item.profit_total
            item.management_total = updated_item.management_total
            item.tax_total = updated_item.tax_total
            item.comprehensive_total = updated_item.comprehensive_total
            item.full_cost_unit_price = updated_item.full_cost_unit_price
            item.profit_rate = updated_item.profit_rate
            item.management_rate = updated_item.management_rate
            item.tax_rate = updated_item.tax_rate

        return item
    
    def delete_item(self, item_id: int) -> bool:
        """删除明细项目"""
        try:
            self.db.execute_update(
                "DELETE FROM bidding_detail_items WHERE id = %s",
                (item_id,)
            )
            return True
        except Exception as e:
            print(f"删除明细项目失败: {e}")
            return False
    
    def delete_items_by_detail(self, detail_id: int) -> bool:
        """删除指定明细表的所有项目"""
        try:
            self.db.execute_update(
                "DELETE FROM bidding_detail_items WHERE detail_id = %s",
                (detail_id,)
            )
            return True
        except Exception as e:
            print(f"删除明细项目失败: {e}")
            return False
    
    def get_versions(self, bidding_id: int, summary_item_id: int) -> List[str]:
        """获取指定汇总项的所有版本号"""
        sql = """
        SELECT DISTINCT version FROM bidding_details 
        WHERE bidding_id = %s AND summary_item_id = %s
        ORDER BY version
        """
        result = self.db.execute_query(sql, (bidding_id, summary_item_id))
        return [row['version'] for row in result]

    def get_summary_item_ids_with_detail(self, bidding_id: int) -> List[int]:
        """获取指定投标下所有有明细的汇总项ID列表"""
        sql = """
        SELECT DISTINCT summary_item_id FROM bidding_details 
        WHERE bidding_id = %s AND summary_item_id IS NOT NULL
        """
        result = self.db.execute_query(sql, (bidding_id,))
        return [row['summary_item_id'] for row in result if row['summary_item_id']]

    def get_by_summary_id(self, summary_id: int) -> List[BiddingDetail]:
        """根据汇总表版本ID获取所有明细记录"""
        sql = """
        SELECT * FROM bidding_details 
        WHERE summary_id = %s
        ORDER BY id
        """
        result = self.db.execute_query(sql, (summary_id,))

        details = []
        for row in result:
            detail = BiddingDetail(
                id=row['id'],
                bidding_id=row['bidding_id'],
                summary_id=row.get('summary_id', 0),
                summary_item_id=row['summary_item_id'] or 0,
                summary_item_name=row.get('summary_item_name', ''),
                version=row['version'],
                created_at=row['created_at'],
                updated_at=row['updated_at'],
                created_by=row['created_by'] or '',
                remark=row['remark'] or ''
            )
            # 加载明细项目
            detail.items = self.get_items(detail.id)
            details.append(detail)

        return details
