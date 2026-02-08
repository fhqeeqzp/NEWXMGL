"""
投标明细管理器
负责投标明细的业务逻辑处理
"""
from typing import List, Optional, Dict, Any, Callable
from datetime import datetime

from ..data.detail_model import BiddingDetail, DetailItem
from ..data.detail_db import DetailDatabase


class DetailManager:
    """投标明细管理器类"""
    
    def __init__(self, db_manager=None):
        """
        初始化明细管理器
        :param db_manager: 数据库管理器实例
        """
        self.db_manager = db_manager
        self.db = DetailDatabase(db_manager)
        
        # 观察者列表（用于UI更新通知）
        self._observers: List[Callable] = []
    
    # ==================== 观察者模式 ====================
    
    def add_observer(self, callback: Callable):
        """添加观察者"""
        if callback not in self._observers:
            self._observers.append(callback)
    
    def remove_observer(self, callback: Callable):
        """移除观察者"""
        if callback in self._observers:
            self._observers.remove(callback)
    
    def _notify_observers(self, event_type: str, data: Any = None):
        """通知所有观察者"""
        for callback in self._observers:
            try:
                callback(event_type, data)
            except Exception as e:
                print(f"通知观察者失败: {e}")
    
    # ==================== 数据库初始化 ====================
    
    def init_database(self) -> bool:
        """
        初始化明细数据库表
        :return: 是否成功
        """
        return self.db.init_tables()
    
    # ==================== 明细保存（核心方法）====================
    
    def save_detail(self, detail: BiddingDetail, update_summary: bool = True) -> tuple:
        """
        保存投标明细（核心方法）- 优化版：使用批量插入
        
        流程：
        1. 保存明细主表到 bidding_details
        2. 批量保存明细项目到 bidding_detail_items（树形结构）
        3. 计算各项费用汇总
        4. 更新对应汇总项的报价数据（如果 update_summary=True）
        5. 通知观察者刷新UI
        
        :param detail: 投标明细对象
        :param update_summary: 是否更新汇总表
        :return: (是否成功, 明细表ID或错误信息)
        """
        import time
        start_time = time.time()
        
        if not self.db_manager:
            return False, "数据库未连接"
        
        try:
            print(f"[save_detail] 开始保存: bidding_id={detail.bidding_id}, summary_id={detail.summary_id}, summary_item_name={detail.summary_item_name}")
            
            # 0. 始终使用名称查找最新的 summary_item_id（因为ID每次保存都会变化）
            if detail.summary_item_name:
                latest_id = self._get_latest_summary_item_id(
                    detail.bidding_id, detail.summary_item_name
                )
                if latest_id:
                    if detail.summary_item_id != latest_id:
                        print(f"[save_detail] 更新summary_item_id: {detail.summary_item_id} -> {latest_id} ({detail.summary_item_name})")
                        detail.summary_item_id = latest_id
                else:
                    print(f"[save_detail] 警告: 未找到汇总项 '{detail.summary_item_name}'")
            
            # 1. 保存明细主表
            t1 = time.time()
            if detail.id:
                # 更新现有记录
                detail = self.db.update(detail)
                # 删除旧的明细项目（重新保存）
                self.db.delete_items_by_detail(detail.id)
            else:
                # 插入新记录
                detail = self.db.insert(detail)
            print(f"[性能-detail_manager] 保存主表: {(time.time() - t1)*1000:.2f}ms")
            
            if not detail.id:
                return False, "保存明细主表失败"
            
            # 2. 批量保存明细项目（优化版）
            t1 = time.time()
            self._save_items_batch(detail.id, detail.items)
            print(f"[性能-detail_manager] 批量保存项目: {(time.time() - t1)*1000:.2f}ms")
            
            # 3. 计算汇总数据
            t1 = time.time()
            summary_data = detail.calculate_summary()
            print(f"[性能-detail_manager] 计算汇总: {(time.time() - t1)*1000:.2f}ms")
            
            # 4. 更新汇总表（如果需要）
            if update_summary and detail.summary_item_id:
                t1 = time.time()
                self._update_summary_item(detail.summary_item_id, summary_data)
                print(f"[性能-detail_manager] 更新汇总表: {(time.time() - t1)*1000:.2f}ms")
            
            # 5. 通知观察者
            t1 = time.time()
            self._notify_observers('DETAIL_SAVED', {
                'bidding_id': detail.bidding_id,
                'detail_id': detail.id,
                'summary_item_id': detail.summary_item_id,
                'summary_data': summary_data
            })
            print(f"[性能-detail_manager] 通知观察者: {(time.time() - t1)*1000:.2f}ms")
            
            print(f"[性能-detail_manager] save_detail 总计: {(time.time() - start_time)*1000:.2f}ms")
            return True, detail.id
            
        except Exception as e:
            return False, f"保存明细失败: {e}"
    
    def _save_items_batch(self, detail_id: int, items: List[DetailItem]) -> int:
        """
        批量保存明细项目（优化版）
        
        :param detail_id: 明细表ID
        :param items: 明细项目列表
        :return: 保存的项目数量
        """
        import time
        start_time = time.time()
        
        # 第一步：扁平化所有项目，计算每个项目的值
        flat_items = []
        
        def flatten_items(items_list: List[DetailItem], parent_id: int = None, level: int = 0):
            for idx, item in enumerate(items_list):
                # 计算叶子节点的合价
                if not item.children:
                    item.calculate_totals()
                
                # 添加到扁平列表
                flat_items.append({
                    'item': item,
                    'parent_id': parent_id,
                    'sort_order': idx,
                    'level': level
                })
                
                # 递归处理子节点
                if item.children:
                    flatten_items(item.children, None, level + 1)  # parent_id暂时为None
        
        flatten_items(items)
        print(f"[性能-detail_manager] 扁平化项目: {(time.time() - start_time)*1000:.2f}ms, 共{len(flat_items)}项")
        
        # 第二步：批量插入所有项目（分两轮：第一轮插入，第二轮更新parent_id）
        t1 = time.time()
        if flat_items:
            # 第一轮：批量插入所有项目（parent_id暂时为NULL）
            sql = """
            INSERT INTO bidding_detail_items
            (detail_id, parent_id, sequence, name, specification, description, unit, quantity, unit_price, total_price,
             labor_price, labor_total, main_material_price, material_total, 
             aux_material_price, auxiliary_total, machinery_price, machine_total,
             other_price, other_total, management_total, tax_total, comprehensive_total,
             sort_order, remark)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            params_list = []
            for info in flat_items:
                item = info['item']
                params = (
                    detail_id,
                    None,  # parent_id暂时为NULL，后面更新
                    item.sequence if item.sequence else '',  # 序号
                    item.name,
                    item.specification if item.specification else '',  # 规格型号
                    item.description if item.description else '',  # 项目特征描述
                    item.unit,
                    item.quantity,
                    item.unit_price,
                    item.total_price,
                    item.labor_price,
                    item.labor_total,
                    item.main_material_price,
                    item.material_total,
                    item.aux_material_price,
                    item.auxiliary_total,
                    item.machinery_price,
                    item.machine_total,
                    item.other_price,
                    item.other_total,
                    item.management_total,
                    item.tax_total,
                    item.comprehensive_total if item.comprehensive_total else item.total_price,
                    info['sort_order'],
                    item.remark if item.remark else ''  # 备注
                )
                params_list.append(params)
            
            # 批量插入
            conn = self.db_manager.get_connection()
            cursor = conn.cursor()
            try:
                print(f"[批量插入] 准备插入 {len(params_list)} 条记录")
                
                # 检查第一条记录的参数
                if params_list:
                    print(f"[批量插入] 第一条记录参数数量: {len(params_list[0])}")
                    print(f"[批量插入] 第一条记录参数: {params_list[0]}")
                
                result = cursor.executemany(sql, params_list)
                print(f"[批量插入] executemany 结果: {result}")
                
                conn.commit()
                print(f"[批量插入] 提交成功")
                
                # 获取插入的第一个ID
                cursor.execute("SELECT LAST_INSERT_ID() as id")
                first_id_result = cursor.fetchone()
                print(f"[批量插入] fetchone结果: {first_id_result}, 类型: {type(first_id_result)}")
                
                # 处理不同的返回类型（字典或元组）
                if isinstance(first_id_result, dict):
                    first_id = first_id_result.get('id')
                elif isinstance(first_id_result, (list, tuple)) and len(first_id_result) > 0:
                    first_id = first_id_result[0]
                else:
                    first_id = None
                
                print(f"[批量插入] 第一个ID: {first_id}")
                
                if first_id is None:
                    raise Exception("无法获取插入的ID")
                
                # 为每个项目分配ID
                for i, info in enumerate(flat_items):
                    info['item'].id = first_id + i
                
                # 第二轮：更新parent_id（建立树形结构）
                update_count = 0
                for info in flat_items:
                    item = info['item']
                    if item.children:
                        # 这是一个父节点，更新其子节点的parent_id
                        parent_db_id = item.id
                        for child in item.children:
                            if child.id:
                                cursor.execute(
                                    "UPDATE bidding_detail_items SET parent_id = %s WHERE id = %s",
                                    (parent_db_id, child.id)
                                )
                                update_count += 1
                
                conn.commit()
                print(f"[批量插入] 更新了 {update_count} 个子节点的parent_id")
                    
            except Exception as e:
                print(f"[批量插入错误] {type(e).__name__}: {e}")
                import traceback
                traceback.print_exc()
                conn.rollback()
                raise
            finally:
                cursor.close()
        
        print(f"[性能-detail_manager] 批量插入: {(time.time() - start_time)*1000:.2f}ms")
        return len(flat_items)
    
    def _save_items_recursive(self, detail_id: int, items: List[DetailItem], 
                             parent_id: int = None, start_order: int = 0) -> int:
        """
        递归保存明细项目
        
        :param detail_id: 明细表ID
        :param items: 明细项目列表
        :param parent_id: 父节点ID
        :param start_order: 起始排序顺序
        :return: 保存的项目数量
        """
        count = 0
        for idx, item in enumerate(items):
            # 设置明细表ID和父节点ID
            item.detail_id = detail_id
            item.parent_id = parent_id
            item.sort_order = start_order + idx

            # 先递归保存子节点（确保子节点的ID已生成）
            if item.children:
                # 先保存当前项目（父节点），获取ID
                saved_item = self.db.insert_item(item)
                if saved_item.id:
                    count += 1
                    # 递归保存子节点
                    count += self._save_items_recursive(
                        detail_id, item.children, saved_item.id, 0
                    )
                    # 子节点保存完成后，重新计算父节点的汇总值
                    self._calculate_parent_totals(item)
                    # 更新父节点的合价值到数据库
                    self.db.update_item(item)
            else:
                # 叶子节点：计算合价并保存
                item.calculate_totals()
                saved_item = self.db.insert_item(item)
                if saved_item.id:
                    count += 1
        
        return count
    
    def _calculate_parent_totals(self, parent_item: DetailItem):
        """计算父级节点的汇总值（从子节点汇总）"""
        # 重置汇总值
        total_price = 0.0
        labor_total = 0.0
        material_total = 0.0
        auxiliary_total = 0.0
        machine_total = 0.0
        other_total = 0.0
        management_total = 0.0
        tax_total = 0.0
        comprehensive_total = 0.0
        
        # 累加所有子节点的值
        for child in parent_item.children:
            total_price += child.total_price
            labor_total += child.labor_total
            material_total += child.material_total
            auxiliary_total += child.auxiliary_total
            machine_total += child.machine_total
            other_total += child.other_total
            management_total += child.management_total
            tax_total += child.tax_total
            comprehensive_total += child.comprehensive_total
        
        # 更新父节点的值
        parent_item.total_price = total_price
        parent_item.labor_total = labor_total
        parent_item.material_total = material_total
        parent_item.auxiliary_total = auxiliary_total
        parent_item.machine_total = machine_total
        parent_item.other_total = other_total
        parent_item.management_total = management_total
        parent_item.tax_total = tax_total
        parent_item.comprehensive_total = comprehensive_total
    
    def _update_summary_item(self, summary_item_id: int, summary_data: dict):
        """
        更新汇总项的报价数据

        :param summary_item_id: 汇总项ID
        :param summary_data: 汇总数据字典
        """
        if not self.db_manager or not summary_item_id:
            return

        try:
            sql = """
            UPDATE bidding_summary_items
            SET quote_price = %s,
                labor_fee = %s,
                main_material_fee = %s,
                aux_material_fee = %s,
                machinery_fee = %s,
                other_fee = %s,
                profit_fee = %s,
                management_fee = %s,
                tax_fee = %s
            WHERE id = %s
            """
            params = (
                summary_data.get('quote_price', 0),
                summary_data.get('labor_fee', 0),
                summary_data.get('main_material_fee', 0),
                summary_data.get('aux_material_fee', 0),
                summary_data.get('machinery_fee', 0),
                summary_data.get('other_fee', 0),
                summary_data.get('profit_fee', 0),
                summary_data.get('management_fee', 0),
                summary_data.get('tax_fee', 0),
                summary_item_id
            )
            self.db_manager.execute_update(sql, params)
            
            # 通知汇总表更新
            self._notify_observers('SUMMARY_UPDATED', {
                'summary_item_id': summary_item_id,
                'summary_data': summary_data
            })
            
        except Exception as e:
            print(f"更新汇总项失败: {e}")
    
    def _get_latest_summary_item_id(self, bidding_id: int, summary_item_name: str) -> Optional[int]:
        """
        根据名称查找最新的汇总项ID（因为ID每次保存都会变化）
        
        :param bidding_id: 投标ID
        :param summary_item_name: 汇总项名称
        :return: 最新的汇总项ID
        """
        sql = """
        SELECT bsi.id as summary_item_id
        FROM bidding_summary_items bsi
        JOIN bidding_summaries bs ON bsi.summary_id = bs.id
        WHERE bs.bidding_id = %s AND bsi.name = %s
        ORDER BY bs.created_at DESC LIMIT 1
        """
        result = self.db_manager.execute_query(sql, (bidding_id, summary_item_name))
        
        if result and len(result) > 0:
            return result[0].get('summary_item_id')
        return None
    
    # ==================== 明细查询 ====================
    
    def get_detail(self, detail_id: int) -> Optional[BiddingDetail]:
        """
        根据ID获取明细
        :param detail_id: 明细表ID
        :return: 明细对象
        """
        return self.db.get_by_id(detail_id)
    
    def get_detail_by_summary_item(self, bidding_id: int, summary_item_id: int,
                                   version: str = None) -> Optional[BiddingDetail]:
        """
        根据汇总项ID获取明细
        :param bidding_id: 投标ID
        :param summary_item_id: 汇总项ID
        :param version: 版本号（None表示获取最新版本）
        :return: 明细对象
        """
        return self.db.get_by_summary_item(bidding_id, summary_item_id, version)
    
    def get_detail_by_summary_item_name(self, bidding_id: int, summary_item_name: str,
                                        summary_id: int = None, version: str = None) -> Optional[BiddingDetail]:
        """
        根据汇总项名称获取明细（因为ID每次保存都会变化）
        :param bidding_id: 投标ID
        :param summary_item_name: 汇总项名称
        :param summary_id: 汇总表版本ID（优先使用）
        :param version: 版本号（None表示获取最新版本）
        :return: 明细对象
        """
        return self.db.get_by_summary_item_name(bidding_id, summary_item_name, summary_id, version)
    
    def get_versions(self, bidding_id: int, summary_item_id: int) -> List[str]:
        """
        获取指定汇总项的所有版本号
        :param bidding_id: 投标ID
        :param summary_item_id: 汇总项ID
        :return: 版本号列表
        """
        return self.db.get_versions(bidding_id, summary_item_id)
    
    # ==================== 明细删除 ====================

    def delete_detail(self, detail_id: int) -> tuple:
        """
        删除明细
        :param detail_id: 明细表ID
        :return: (是否成功, 错误信息)
        """
        success = self.db.delete(detail_id)
        if success:
            self._notify_observers('DETAIL_DELETED', {'detail_id': detail_id})
            return True, "删除成功"
        else:
            return False, "删除失败"

    # ==================== 版本管理 ====================

    def get_details_by_summary_id(self, summary_id: int) -> List[BiddingDetail]:
        """
        根据汇总表版本ID获取所有明细记录
        :param summary_id: 汇总表版本ID
        :return: 明细记录列表
        """
        return self.db.get_by_summary_id(summary_id)

    def copy_details_to_new_summary(self, old_summary_id: int, new_summary_id: int, 
                                    new_version: str, item_name_mapping: dict) -> bool:
        """
        复制明细数据到新版本
        :param old_summary_id: 原汇总表版本ID
        :param new_summary_id: 新汇总表版本ID
        :param new_version: 新版本号
        :param item_name_mapping: 汇总项名称映射（旧名称 -> 新名称）
        :return: 是否成功
        """
        try:
            # 获取原版本的所有明细
            old_details = self.db.get_by_summary_id(old_summary_id)
            print(f"[复制明细] 找到 {len(old_details)} 条原版本明细记录")

            for old_detail in old_details:
                # 创建新的明细记录
                new_detail = BiddingDetail(
                    bidding_id=old_detail.bidding_id,
                    summary_id=new_summary_id,
                    summary_item_id=0,  # 新的汇总项ID会在保存后更新
                    summary_item_name=old_detail.summary_item_name,
                    version=new_version,
                    created_by=old_detail.created_by,
                    remark=old_detail.remark
                )

                # 复制明细项目
                def copy_items(old_items: List[DetailItem], parent_id: int = None) -> List[DetailItem]:
                    new_items = []
                    for old_item in old_items:
                        new_item = DetailItem(
                            detail_id=0,  # 临时值，保存后会更新
                            parent_id=parent_id,
                            sequence=old_item.sequence,
                            name=old_item.name,
                            specification=old_item.specification,
                            description=old_item.description,
                            unit=old_item.unit,
                            quantity=old_item.quantity,
                            unit_price=old_item.unit_price,
                            total_price=old_item.total_price,
                            labor_price=old_item.labor_price,
                            main_material_price=old_item.main_material_price,
                            main_material_loss_rate=old_item.main_material_loss_rate,
                            aux_material_price=old_item.aux_material_price,
                            machinery_price=old_item.machinery_price,
                            other_price=old_item.other_price,
                            labor_total=old_item.labor_total,
                            material_total=old_item.material_total,
                            auxiliary_total=old_item.auxiliary_total,
                            machine_total=old_item.machine_total,
                            other_total=old_item.other_total,
                            profit_total=old_item.profit_total,
                            management_total=old_item.management_total,
                            tax_total=old_item.tax_total,
                            comprehensive_total=old_item.comprehensive_total,
                            remark=old_item.remark,
                            sort_order=old_item.sort_order,
                            level=old_item.level
                        )
                        # 递归复制子节点
                        if old_item.children:
                            new_item.children = copy_items(old_item.children, new_item.id)
                        new_items.append(new_item)
                    return new_items

                new_detail.items = copy_items(old_detail.items)

                # 保存新的明细记录
                success, result = self.save_detail(new_detail, update_summary=False)
                if not success:
                    print(f"[复制明细] 保存明细失败: {result}")
                    continue

                print(f"[复制明细] 已复制明细: {old_detail.summary_item_name}")

            print(f"[复制明细] 复制完成")
            return True

        except Exception as e:
            print(f"[复制明细] 错误: {e}")
            import traceback
            traceback.print_exc()
            return False

    # ==================== 辅助方法 ====================
    
    def calculate_summary(self, items: List[DetailItem]) -> dict:
        """
        计算明细汇总数据 - 按位置一一对应
        
        对应关系：
        - 汇总表双击行 = 明细表顶级节点
        - 双击行的下级1 = 明细顶级下级1
        - 双击行的下级2 = 明细顶级下级2
        - 以此类推...
        
        :param items: 明细项目列表
        :return: 汇总数据字典（数值已四舍五入到2位小数）
        """
        summary = {
            'quote_price': 0.0,
            'labor_fee': 0.0,
            'main_material_fee': 0.0,
            'aux_material_fee': 0.0,
            'machinery_fee': 0.0,
            'other_fee': 0.0,
            'management_fee': 0.0,
            'tax_fee': 0.0,
        }
        
        def accumulate_by_position(item: DetailItem):
            """按位置累加节点值"""
            summary['quote_price'] += item.total_price
            summary['labor_fee'] += item.labor_total
            summary['main_material_fee'] += item.material_total
            summary['aux_material_fee'] += item.auxiliary_total
            summary['machinery_fee'] += item.machine_total
            summary['other_fee'] += item.other_total
            summary['management_fee'] += item.management_total
            summary['tax_fee'] += item.tax_total
            
            # 递归处理子节点（一一对应）
            for child in item.children:
                accumulate_by_position(child)
        
        # 遍历所有顶级节点
        for item in items:
            accumulate_by_position(item)
        
        # 四舍五入到2位小数，避免浮点精度问题
        return {k: round(v, 2) for k, v in summary.items()}
    
    def create_new_version(self, bidding_id: int, summary_item_id: int,
                          base_version: str = None) -> str:
        """
        创建新版本号
        
        :param bidding_id: 投标ID
        :param summary_item_id: 汇总项ID
        :param base_version: 基础版本号（None表示自动生成）
        :return: 新版本号
        """
        if base_version:
            # 基于指定版本递增
            try:
                if base_version.startswith('V'):
                    version_num = float(base_version[1:])
                    new_version = f"V{version_num + 0.1:.1f}"
                else:
                    new_version = f"V{float(base_version) + 0.1:.1f}"
            except:
                new_version = "V1.0"
        else:
            # 获取现有版本列表
            versions = self.get_versions(bidding_id, summary_item_id)
            if not versions:
                new_version = "V1.0"
            else:
                # 找到最大版本号并递增
                max_version = 0.0
                for v in versions:
                    try:
                        if v.startswith('V'):
                            version_num = float(v[1:])
                        else:
                            version_num = float(v)
                        max_version = max(max_version, version_num)
                    except:
                        continue
                new_version = f"V{max_version + 0.1:.1f}"
        
        return new_version
