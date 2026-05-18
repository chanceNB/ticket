"""
TicketBot 主控类

携程/大麦抢票系统的主控制器，协调驱动层、页面层、业务层和反检测模块。
"""

import asyncio
import json
import logging
import signal
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('logs/ticket_bot.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class TicketBot:
    """
    抢票机器人主控类

    负责协调各模块工作，管理任务生命周期，处理异常和重试。

    Attributes:
        config: 全局配置字典
        drivers: 浏览器驱动实例字典
        accounts: 账号管理器实例
        scheduler: 任务调度器实例
        anti_detect: 反检测模块实例
        running: 运行状态标志
    """

    def __init__(self, config_path: str = "config/config.json") -> None:
        """
        初始化 TicketBot

        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.config: Dict[str, Any] = {}
        self.drivers: Dict[str, Any] = {}
        self.accounts: Optional[Any] = None
        self.scheduler: Optional[Any] = None
        self.anti_detect: Optional[Any] = None
        self.running: bool = False
        self._shutdown_event: asyncio.Event = asyncio.Event()

        # 确保日志目录存在
        Path("logs").mkdir(exist_ok=True)

        logger.info("TicketBot 实例已创建")

    async def initialize(self) -> bool:
        """
        初始化所有模块

        Returns:
            bool: 初始化是否成功
        """
        try:
            logger.info("开始初始化 TicketBot...")

            # 加载配置
            if not await self._load_config():
                return False

            # 初始化反检测模块
            await self._init_anti_detect()

            # 初始化账号管理器
            await self._init_account_manager()

            # 初始化调度器
            await self._init_scheduler()

            # 设置信号处理
            self._setup_signal_handlers()

            logger.info("TicketBot 初始化完成")
            return True

        except Exception as e:
            logger.error(f"初始化失败: {e}")
            return False

    async def _load_config(self) -> bool:
        """
        加载配置文件

        Returns:
            bool: 加载是否成功
        """
        try:
            config_file = Path(self.config_path)
            if not config_file.exists():
                logger.error(f"配置文件不存在: {self.config_path}")
                return False

            with open(config_file, 'r', encoding='utf-8') as f:
                self.config = json.load(f)

            logger.info(f"配置加载成功: {self.config_path}")
            return True

        except json.JSONDecodeError as e:
            logger.error(f"配置文件格式错误: {e}")
            return False
        except Exception as e:
            logger.error(f"加载配置失败: {e}")
            return False

    async def _init_anti_detect(self) -> None:
        """初始化反检测模块"""
        try:
            from anti_detection.fingerprint_manager import FingerprintManager
            from anti_detection.behavior_simulator import BehaviorSimulator

            fingerprint_config = self.config.get('anti_detection', {}).get('fingerprint', {})
            behavior_config = self.config.get('anti_detection', {}).get('behavior', {})

            self.anti_detect = {
                'fingerprint': FingerprintManager(fingerprint_config),
                'behavior': BehaviorSimulator(behavior_config)
            }

            logger.info("反检测模块初始化完成")
        except ImportError as e:
            logger.warning(f"反检测模块未找到: {e}")
            self.anti_detect = None
        except Exception as e:
            logger.error(f"反检测模块初始化失败: {e}")
            self.anti_detect = None

    async def _init_account_manager(self) -> None:
        """初始化账号管理器"""
        try:
            from core.account_manager import AccountManager

            accounts_config = self.config.get('accounts', {})
            self.accounts = AccountManager(accounts_config)

            logger.info(f"账号管理器初始化完成，共 {len(accounts_config)} 个账号")
        except ImportError as e:
            logger.warning(f"账号管理器未找到: {e}")
            self.accounts = None
        except Exception as e:
            logger.error(f"账号管理器初始化失败: {e}")
            self.accounts = None

    async def _init_scheduler(self) -> None:
        """初始化任务调度器"""
        try:
            from core.task_scheduler import TaskScheduler

            scheduler_config = self.config.get('scheduler', {})
            self.scheduler = TaskScheduler(scheduler_config)

            logger.info("任务调度器初始化完成")
        except ImportError as e:
            logger.warning(f"任务调度器未找到: {e}")
            self.scheduler = None
        except Exception as e:
            logger.error(f"任务调度器初始化失败: {e}")
            self.scheduler = None

    def _setup_signal_handlers(self) -> None:
        """设置信号处理器"""
        def signal_handler(signum, frame):
            logger.info(f"收到信号 {signum}，开始优雅关闭...")
            self._shutdown_event.set()

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        logger.info("信号处理器设置完成")

    async def create_driver(self, account_id: str, platform: str = "ctrip") -> Optional[Any]:
        """
        为指定账号创建浏览器驱动

        Args:
            account_id: 账号ID
            platform: 平台名称 (ctrip/damai)

        Returns:
            驱动实例或 None
        """
        try:
            from drivers.playwright_driver import PlaywrightDriver

            driver_config = self.config.get('driver', {})
            driver = PlaywrightDriver(driver_config)

            # 应用反检测配置
            if self.anti_detect and 'fingerprint' in self.anti_detect:
                fingerprint = self.anti_detect['fingerprint'].generate(account_id)
                await driver.apply_fingerprint(fingerprint)

            self.drivers[account_id] = driver
            logger.info(f"驱动创建成功: {account_id}")
            return driver

        except ImportError as e:
            logger.error(f"驱动模块未找到: {e}")
            return None
        except Exception as e:
            logger.error(f"创建驱动失败: {e}")
            return None

    async def execute_task(self, account_id: str, task_config: Dict[str, Any]) -> bool:
        """
        执行单个抢票任务

        Args:
            account_id: 账号ID
            task_config: 任务配置

        Returns:
            bool: 任务是否成功
        """
        driver = None
        try:
            platform = task_config.get('platform', 'ctrip')

            # 创建驱动
            driver = await self.create_driver(account_id, platform)
            if not driver:
                return False

            # 根据平台执行对应逻辑
            if platform == 'ctrip':
                return await self._execute_ctrip_task(driver, account_id, task_config)
            elif platform == 'damai':
                return await self._execute_damai_task(driver, account_id, task_config)
            else:
                logger.error(f"不支持的平台: {platform}")
                return False

        except Exception as e:
            logger.error(f"任务执行失败 [{account_id}]: {e}")
            return False
        finally:
            if driver:
                await driver.close()
                if account_id in self.drivers:
                    del self.drivers[account_id]

    async def _execute_ctrip_task(self, driver: Any, account_id: str, task_config: Dict[str, Any]) -> bool:
        """
        执行携程抢票任务

        Args:
            driver: 浏览器驱动
            account_id: 账号ID
            task_config: 任务配置

        Returns:
            bool: 任务是否成功
        """
        try:
            from adapters.ctrip_adapter import CtripAdapter

            adapter = CtripAdapter(driver, task_config)
            return await adapter.execute(account_id, task_config)

        except ImportError as e:
            logger.error(f"携程适配器未找到: {e}")
            return False
        except Exception as e:
            logger.error(f"携程任务执行失败: {e}")
            return False

    async def _execute_damai_task(self, driver: Any, account_id: str, task_config: Dict[str, Any]) -> bool:
        """
        执行大麦抢票任务

        Args:
            driver: 浏览器驱动
            account_id: 账号ID
            task_config: 任务配置

        Returns:
            bool: 任务是否成功
        """
        try:
            from adapters.damai_adapter import DamaiAdapter

            adapter = DamaiAdapter(driver, task_config)
            return await adapter.execute(account_id, task_config)

        except ImportError as e:
            logger.error(f"大麦适配器未找到: {e}")
            return False
        except Exception as e:
            logger.error(f"大麦任务执行失败: {e}")
            return False

    async def run_scheduled_tasks(self) -> None:
        """运行定时任务调度"""
        if not self.scheduler:
            logger.warning("调度器未初始化，跳过定时任务")
            return

        try:
            tasks = self.config.get('tasks', [])
            if not tasks:
                logger.warning("没有配置任务")
                return

            for task in tasks:
                if self._shutdown_event.is_set():
                    break

                account_id = task.get('account_id')
                if not account_id:
                    continue

                # 检查是否到达执行时间
                execute_time = task.get('execute_time')
                if execute_time:
                    await self._wait_until(execute_time)

                if self._shutdown_event.is_set():
                    break

                # 执行任务
                logger.info(f"开始执行任务: {task.get('name', 'unnamed')}")
                result = await self.execute_task(account_id, task)
                logger.info(f"任务执行结果: {'成功' if result else '失败'}")

        except Exception as e:
            logger.error(f"定时任务执行出错: {e}")

    async def _wait_until(self, target_time: str) -> None:
        """
        等待直到指定时间

        Args:
            target_time: 目标时间 (HH:MM:SS 格式)
        """
        try:
            now = datetime.now()
            target = datetime.strptime(target_time, "%H:%M:%S")
            target = target.replace(year=now.year, month=now.month, day=now.day)

            if target < now:
                # 如果目标时间已过，设置为明天
                from datetime import timedelta
                target += timedelta(days=1)

            wait_seconds = (target - now).total_seconds()
            if wait_seconds > 0:
                logger.info(f"等待 {wait_seconds:.0f} 秒后执行任务...")
                try:
                    await asyncio.wait_for(
                        self._shutdown_event.wait(),
                        timeout=wait_seconds
                    )
                except asyncio.TimeoutError:
                    pass

        except ValueError as e:
            logger.error(f"时间格式错误: {e}")

    async def run_single_task(self, account_id: str, task_name: Optional[str] = None) -> bool:
        """
        运行单个任务（立即执行）

        Args:
            account_id: 账号ID
            task_name: 任务名称（可选）

        Returns:
            bool: 任务是否成功
        """
        tasks = self.config.get('tasks', [])
        task = None

        if task_name:
            task = next((t for t in tasks if t.get('name') == task_name), None)
        else:
            task = next((t for t in tasks if t.get('account_id') == account_id), None)

        if not task:
            logger.error(f"未找到任务: account_id={account_id}, task_name={task_name}")
            return False

        return await self.execute_task(account_id, task)

    async def run_all_tasks(self) -> List[tuple]:
        """
        并发执行所有任务

        Returns:
            List[tuple]: [(account_id, result), ...]
        """
        tasks = self.config.get('tasks', [])
        if not tasks:
            logger.warning("没有配置任务")
            return []

        results = []
        semaphore = asyncio.Semaphore(self.config.get('max_concurrent', 3))

        async def run_with_limit(task: Dict[str, Any]) -> tuple:
            async with semaphore:
                account_id = task.get('account_id', 'unknown')
                result = await self.execute_task(account_id, task)
                return (account_id, result)

        # 创建所有任务
        coroutines = [run_with_limit(task) for task in tasks]

        # 并发执行
        results = await asyncio.gather(*coroutines, return_exceptions=True)

        # 处理异常结果
        processed_results = []
        for i, result in enumerate(results):
            account_id = tasks[i].get('account_id', f'task_{i}')
            if isinstance(result, Exception):
                logger.error(f"任务异常 [{account_id}]: {result}")
                processed_results.append((account_id, False))
            else:
                processed_results.append(result)

        return processed_results

    async def shutdown(self) -> None:
        """优雅关闭所有资源"""
        logger.info("开始关闭 TicketBot...")
        self.running = False
        self._shutdown_event.set()

        # 关闭所有驱动
        for account_id, driver in list(self.drivers.items()):
            try:
                await driver.close()
                logger.info(f"驱动已关闭: {account_id}")
            except Exception as e:
                logger.error(f"关闭驱动失败 [{account_id}]: {e}")

        self.drivers.clear()
        logger.info("TicketBot 已关闭")

    async def health_check(self) -> Dict[str, Any]:
        """
        健康检查

        Returns:
            健康状态字典
        """
        status = {
            'initialized': bool(self.config),
            'running': self.running,
            'drivers_active': len(self.drivers),
            'accounts_loaded': self.accounts is not None,
            'scheduler_ready': self.scheduler is not None,
            'anti_detect_ready': self.anti_detect is not None,
            'timestamp': datetime.now().isoformat()
        }

        return status

    def get_status(self) -> Dict[str, Any]:
        """
        获取当前状态

        Returns:
            状态字典
        """
        return {
            'config_loaded': bool(self.config),
            'running': self.running,
            'active_drivers': list(self.drivers.keys()),
            'tasks_configured': len(self.config.get('tasks', [])),
            'accounts_configured': len(self.config.get('accounts', {}))
        }
