#!/usr/bin/env python3
"""
携程/大麦抢票系统 - 入口程序

使用方法:
    python scripts/main.py [命令] [选项]

命令:
    run         运行所有配置的任务（默认）
    schedule    按配置的时间调度执行任务
    single      运行单个任务
    status      显示系统状态
    health      健康检查

示例:
    python scripts/main.py
    python scripts/main.py run --config config/config.json
    python scripts/main.py single --account user1 --task task1
    python scripts/main.py schedule
    python scripts/main.py status
"""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Optional

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from scripts.core.ticket_bot import TicketBot

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        prog='ticket_bot',
        description='携程/大麦抢票系统',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s                           # 运行所有任务
  %(prog)s schedule                  # 按时间调度执行任务
  %(prog)s single -a user1           # 运行 user1 的任务
  %(prog)s single -a user1 -t task1  # 运行 user1 的指定任务
  %(prog)s status                    # 显示系统状态
  %(prog)s health                    # 健康检查
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='可用命令')

    # run 命令 - 运行所有任务
    run_parser = subparsers.add_parser('run', help='运行所有配置的任务')
    run_parser.add_argument(
        '-c', '--config',
        default='config/config.json',
        help='配置文件路径 (默认: config/config.json)'
    )
    run_parser.add_argument(
        '-p', '--parallel',
        action='store_true',
        help='并行执行所有任务'
    )

    # schedule 命令 - 定时调度
    schedule_parser = subparsers.add_parser('schedule', help='按配置时间调度执行任务')
    schedule_parser.add_argument(
        '-c', '--config',
        default='config/config.json',
        help='配置文件路径 (默认: config/config.json)'
    )

    # single 命令 - 单个任务
    single_parser = subparsers.add_parser('single', help='运行单个任务')
    single_parser.add_argument(
        '-c', '--config',
        default='config/config.json',
        help='配置文件路径 (默认: config/config.json)'
    )
    single_parser.add_argument(
        '-a', '--account',
        required=True,
        help='账号ID'
    )
    single_parser.add_argument(
        '-t', '--task',
        help='任务名称（可选，默认使用该账号的第一个任务）'
    )

    # status 命令 - 显示状态
    status_parser = subparsers.add_parser('status', help='显示系统状态')
    status_parser.add_argument(
        '-c', '--config',
        default='config/config.json',
        help='配置文件路径 (默认: config/config.json)'
    )

    # health 命令 - 健康检查
    health_parser = subparsers.add_parser('health', help='执行健康检查')
    health_parser.add_argument(
        '-c', '--config',
        default='config/config.json',
        help='配置文件路径 (默认: config/config.json)'
    )

    return parser


async def cmd_run(args: argparse.Namespace) -> int:
    """
    执行 run 命令

    Args:
        args: 命令行参数

    Returns:
        退出码 (0=成功, 1=失败)
    """
    bot = TicketBot(args.config)

    if not await bot.initialize():
        logger.error("初始化失败")
        return 1

    try:
        if args.parallel:
            logger.info("并行执行所有任务...")
            results = await bot.run_all_tasks()
        else:
            logger.info("顺序执行所有任务...")
            results = []
            for account_id in bot.config.get('accounts', {}).keys():
                result = await bot.run_single_task(account_id)
                results.append((account_id, result))

        # 输出结果
        success_count = sum(1 for _, r in results if r)
        total_count = len(results)
        logger.info(f"任务执行完成: {success_count}/{total_count} 成功")

        for account_id, result in results:
            status = "成功" if result else "失败"
            logger.info(f"  - {account_id}: {status}")

        return 0 if success_count == total_count else 1

    except KeyboardInterrupt:
        logger.info("用户中断")
        return 130
    finally:
        await bot.shutdown()


async def cmd_schedule(args: argparse.Namespace) -> int:
    """
    执行 schedule 命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    bot = TicketBot(args.config)

    if not await bot.initialize():
        logger.error("初始化失败")
        return 1

    try:
        logger.info("启动定时任务调度...")
        await bot.run_scheduled_tasks()
        return 0

    except KeyboardInterrupt:
        logger.info("用户中断")
        return 130
    finally:
        await bot.shutdown()


async def cmd_single(args: argparse.Namespace) -> int:
    """
    执行 single 命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    bot = TicketBot(args.config)

    if not await bot.initialize():
        logger.error("初始化失败")
        return 1

    try:
        logger.info(f"执行任务: account={args.account}, task={args.task or 'default'}")
        result = await bot.run_single_task(args.account, args.task)

        if result:
            logger.info("任务执行成功")
            return 0
        else:
            logger.error("任务执行失败")
            return 1

    except KeyboardInterrupt:
        logger.info("用户中断")
        return 130
    finally:
        await bot.shutdown()


async def cmd_status(args: argparse.Namespace) -> int:
    """
    执行 status 命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    bot = TicketBot(args.config)

    # 只加载配置，不初始化所有模块
    if not await bot._load_config():
        logger.error("加载配置失败")
        return 1

    status = bot.get_status()

    print("\n========== 系统状态 ==========")
    print(f"配置已加载: {'是' if status['config_loaded'] else '否'}")
    print(f"运行中: {'是' if status['running'] else '否'}")
    print(f"活动驱动: {', '.join(status['active_drivers']) or '无'}")
    print(f"配置任务数: {status['tasks_configured']}")
    print(f"配置账号数: {status['accounts_configured']}")
    print("==============================\n")

    return 0


async def cmd_health(args: argparse.Namespace) -> int:
    """
    执行 health 命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    bot = TicketBot(args.config)

    if not await bot.initialize():
        logger.error("初始化失败")
        return 1

    try:
        health = await bot.health_check()

        print("\n========== 健康检查 ==========")
        print(f"已初始化: {'是' if health['initialized'] else '否'}")
        print(f"运行中: {'是' if health['running'] else '否'}")
        print(f"活动驱动数: {health['drivers_active']}")
        print(f"账号管理器: {'就绪' if health['accounts_loaded'] else '未就绪'}")
        print(f"调度器: {'就绪' if health['scheduler_ready'] else '未就绪'}")
        print(f"反检测模块: {'就绪' if health['anti_detect_ready'] else '未就绪'}")
        print(f"检查时间: {health['timestamp']}")
        print("==============================\n")

        # 判断整体健康状态
        is_healthy = all([
            health['initialized'],
            health['accounts_loaded'],
            health['scheduler_ready']
        ])

        return 0 if is_healthy else 1

    finally:
        await bot.shutdown()


async def main_async(args: Optional[list] = None) -> int:
    """
    异步主函数

    Args:
        args: 命令行参数列表

    Returns:
        退出码
    """
    parser = create_parser()
    parsed_args = parser.parse_args(args)

    # 如果没有指定命令，默认使用 run
    if not parsed_args.command:
        parsed_args.command = 'run'
        parsed_args.config = 'config/config.json'
        parsed_args.parallel = False

    # 确保日志目录存在
    Path("logs").mkdir(exist_ok=True)

    # 路由到对应命令
    command_map = {
        'run': cmd_run,
        'schedule': cmd_schedule,
        'single': cmd_single,
        'status': cmd_status,
        'health': cmd_health,
    }

    handler = command_map.get(parsed_args.command)
    if not handler:
        logger.error(f"未知命令: {parsed_args.command}")
        return 1

    return await handler(parsed_args)


def main(args: Optional[list] = None) -> int:
    """
    程序入口

    Args:
        args: 命令行参数列表

    Returns:
        退出码
    """
    try:
        return asyncio.run(main_async(args))
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
        return 130
    except Exception as e:
        logger.exception(f"程序异常: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
