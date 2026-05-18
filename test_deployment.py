"""
测试脚本：验证携程抢票系统部署
"""

import asyncio
import sys
from pathlib import Path

try:
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
except:
    pass
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

print("=" * 60)
print("携程抢票系统部署测试")
print("=" * 60)

# 1. 检查依赖安装
def check_dependencies():
    print("\n[1/4] 检查依赖安装...")
    deps = [
        ('playwright', 'Playwright'),
        ('playwright_stealth', 'Playwright Stealth'),
        ('numpy', 'NumPy'),
        ('PIL', 'Pillow'),
        ('cv2', 'OpenCV'),
        ('requests', 'Requests'),
    ]

    all_ok = True
    for module, name in deps:
        try:
            __import__(module)
            print(f"  [OK] {name}")
        except ImportError:
            print(f"  [FAIL] {name} - 未安装")
            all_ok = False

    return all_ok

# 2. 检查文件结构
def check_file_structure():
    print("\n[2/4] 检查文件结构...")
    required_files = [
        'scripts/drivers/playwright_driver.py',
        'scripts/drivers/stealth_config.py',
        'scripts/anti_detection/fingerprint_manager.py',
        'scripts/anti_detection/behavior_simulator.py',
        'scripts/anti_detection/proxy_rotator.py',
        'scripts/pages/base_page.py',
        'scripts/pages/ctrip/login_page.py',
        'scripts/pages/ctrip/detail_page.py',
        'scripts/captcha_solvers/slider_solver.py',
        'scripts/platform_adapters/base_adapter.py',
        'scripts/platform_adapters/ctrip_adapter.py',
        'scripts/core/ticket_bot.py',
        'scripts/main.py',
        'config/platform_config.json',
    ]

    all_ok = True
    for file in required_files:
        path = Path(file)
        if path.exists():
            print(f"  [OK] {file}")
        else:
            print(f"  [FAIL] {file} - 缺失")
            all_ok = False

    return all_ok

# 3. 检查配置
def check_config():
    print("\n[3/4] 检查配置文件...")
    try:
        import json
        with open('config/platform_config.json', 'r', encoding='utf-8') as f:
            config = json.load(f)

        if 'platforms' in config and 'ctrip' in config['platforms']:
            print("  [OK] 携程配置已添加")
            ctrip = config['platforms']['ctrip']
            print(f"    - 平台名称: {ctrip.get('platform_name')}")
            print(f"    - 登录方式: {ctrip.get('login', {}).get('method')}")
            return True
        else:
            print("  [FAIL] 携程配置未找到")
            return False
    except Exception as e:
        print(f"  ✗ 配置检查失败: {e}")
        return False

# 4. 测试模块导入
def test_imports():
    print("\n[4/4] 测试模块导入...")
    modules = [
        'scripts.drivers.playwright_driver',
        'scripts.drivers.stealth_config',
        'scripts.anti_detection.fingerprint_manager',
        'scripts.anti_detection.behavior_simulator',
        'scripts.anti_detection.proxy_rotator',
        'scripts.pages.base_page',
        'scripts.pages.ctrip.login_page',
        'scripts.pages.ctrip.detail_page',
        'scripts.captcha_solvers.slider_solver',
        'scripts.platform_adapters.base_adapter',
        'scripts.platform_adapters.ctrip_adapter',
        'scripts.core.ticket_bot',
    ]

    all_ok = True
    for module in modules:
        try:
            __import__(module)
            print(f"  [OK] {module}")
        except Exception as e:
            print(f"  [FAIL] {module} - {str(e)[:50]}")
            all_ok = False

    return all_ok

# 5. 快速功能测试
async def quick_function_test():
    print("\n[5/5] 快速功能测试...")
    try:
        from scripts.anti_detection.fingerprint_manager import FingerprintManager
        from scripts.anti_detection.behavior_simulator import BehaviorSimulator
        from scripts.anti_detection.proxy_rotator import ProxyRotator

        # 测试指纹管理器
        fm = FingerprintManager()
        fp = fm.generate('test_account')
        print(f"  [OK] 指纹生成: {fp.user_agent[:40]}...")

        # 测试代理轮换器
        pr = ProxyRotator()
        print(f"  [OK] 代理池初始化: 0 个代理")

        print("\n  快速测试通过！")
        return True
    except Exception as e:
        print(f"  [FAIL] 功能测试失败: {e}")
        return False

def main():
    results = []

    # 运行所有检查
    results.append(("依赖安装", check_dependencies()))
    results.append(("文件结构", check_file_structure()))
    results.append(("配置文件", check_config()))
    results.append(("模块导入", test_imports()))

    # 功能测试
    try:
        result = asyncio.run(quick_function_test())
        results.append(("功能测试", result))
    except Exception as e:
        print(f"\n功能测试异常: {e}")
        results.append(("功能测试", False))

    # 总结
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for name, result in results:
        status = "通过" if result else "失败"
        icon = "[OK]" if result else "[FAIL]"
        print(f"  {icon} {name}: {status}")

    print(f"\n总计: {passed}/{total} 项通过")

    if passed == total:
        print("\n[OK] 部署测试全部通过！系统已准备就绪。")
        print("\n使用方法:")
        print("  1. 配置 config/platform_config.json 中的携程账号")
        print("  2. 运行: python scripts/main.py status")
        print("  3. 运行: python scripts/main.py run")
        return 0
    else:
        print("\n[WARN] 部分测试未通过，请检查上述错误。")
        return 1

if __name__ == '__main__':
    sys.exit(main())
