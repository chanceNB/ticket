# 携程平台抢票脚本迁移计划 - 生产级方案

> **版本**: v2.0 (基于专业审查修订)
> **修订日期**: 2026-05-14
> **预估工作量**: 60-80 小时

---

## 修订说明

基于 Ralplan 共识审查（Architect + Critic）的反馈，本计划进行了以下重大修订：

1. **工作量重新评估**: 12h → **60-80h**（原始评估严重低估）
2. **反检测方案升级**: 基础 CDP → **undetected-chromedriver / Playwright stealth**
3. **架构增强**: 新增 **Page Object 层** 隔离 DOM 细节
4. **验证码方案**: 简单轨迹模拟 → **第三方打码服务 / 深度学习模型**
5. **风险管理**: 新增 **法律合规评估** 章节

---

## RALPLAN-DR 结构摘要

### 原则 (Principles)
1. **风控对抗优先** - 携程反爬机制是首要技术挑战
2. **分层架构** - Page Object → Adapter → Driver 三层隔离
3. **可观测性** - 详细日志 + 性能监控 + 风控触发追踪
4. **失败隔离** - 账号/设备指纹隔离，避免批量封禁
5. **合规边界** - 仅用于个人学习研究，风险评估前置

### 决策驱动因素 (Decision Drivers)
1. **携程风控强度** - Akamai/CDN 级别 bot management，ML 行为分析
2. **多平台架构** - 需支持未来新平台接入
3. **成功率要求** - 生产级可靠性，非原型验证

### 可行方案对比（修订版）

#### Option A: undetected-chromedriver (UC) + Selenium
使用专业反检测封装的 ChromeDriver
- **Pros**: 成熟方案，社区维护，对 Selenium API 兼容
- **Cons**: 仍有被检测可能，Chrome 版本绑定严格
- **适用**: 中高风险场景

#### Option B: Playwright + stealth 插件 (推荐)
Microsoft Playwright + playwright-stealth
- **Pros**: 默认反检测更强，自动等待机制，多浏览器支持
- **Cons**: API 与 Selenium 不同，需要重写驱动层
- **适用**: 高风险场景，长期维护

#### Option C: Puppeteer-extra-stealth (Node.js)
Puppeteer 的 stealth 插件套件
- **Pros**: stealth 插件生态丰富
- **Cons**: 需要 Node.js 运行时，与现有 Python 架构冲突
- **适用**: 如果愿意混合技术栈

**选择**: **Option B (Playwright)**
- 理由：携程风控级别高，Playwright 的默认反检测能力更强
- 长期趋势：Playwright 正在替代 Selenium 成为自动化测试主流

---

## 法律风险评估

### 合规声明
> ⚠️ **本项目仅供个人学习、研究和技术交流使用**

### 潜在风险
| 风险项 | 严重性 | 说明 | 缓解措施 |
|-------|-------|------|---------|
| **违反平台服务条款** | 高 | 携程 ToS 明确禁止自动化工具 | 控制请求频率；使用代理分散请求；不用于商业目的 |
| **账号封禁** | 高 | 检测到自动化后永久封号 | 使用小号测试；账号隔离；失败即停止 |
| **IP 封禁** | 中 | IP 被列入黑名单 | 住宅代理轮换；失败自动切换 |
| **法律责任** | 低 | 极端情况下可能涉及计算机犯罪相关法律 | 仅用于学习研究；不破坏系统；不获取非公开数据 |

### 用户确认
继续实施即表示：
- [ ] 了解并接受上述风险
- [ ] 承诺仅用于个人学习研究
- [ ] 遵守相关平台服务条款和法律法规

---

## 架构设计（修订版）

```
scripts/
├── drivers/
│   ├── __init__.py
│   ├── base_driver.py           # 驱动抽象接口
│   ├── playwright_driver.py     # Playwright 实现（新建）
│   └── stealth_config.py        # 浏览器指纹配置
│
├── pages/                        # Page Object 层（新增）
│   ├── __init__.py
│   ├── base_page.py             # 页面对象基类
│   ├── damai/
│   │   ├── login_page.py
│   │   ├── detail_page.py
│   │   └── order_page.py
│   └── ctrip/
│       ├── login_page.py
│       ├── detail_page.py
│       └── order_page.py
│
├── platform_adapters/
│   ├── __init__.py
│   ├── base_adapter.py          # 平台适配器基类
│   ├── damai_adapter.py         # 大麦适配器（重构）
│   └── ctrip_adapter.py         # 携程适配器（新建）
│
├── captcha_solvers/
│   ├── __init__.py
│   ├── base_solver.py
│   ├── slider_solver.py         # 滑块验证码
│   └── third_party/             # 第三方打码服务
│       ├── two_captcha.py
│       └── super_eagle.py
│
├── anti_detection/
│   ├── __init__.py
│   ├── fingerprint_manager.py   # 设备指纹管理
│   ├── behavior_simulator.py    # 行为模拟（鼠标轨迹等）
│   └── proxy_rotator.py         # 代理池轮换
│
└── core/
    ├── __init__.py
    ├── ticket_bot.py            # 抢票主控
    ├── retry_manager.py         # 重试策略
    └── monitor.py               # 监控日志
```

---

## 实施步骤（60-80小时）

### Phase 0: 法律审查与准备 (2h)
- [ ] 确认用户接受法律风险
- [ ] 设置测试专用账号（非重要账号）

### Phase 1: Playwright 迁移 (16h)

#### Step 1.1: Playwright 环境搭建
**文件**: `requirements.txt` (更新)
```
playwright>=1.40.0
playwright-stealth>=1.0.0
```

**文件**: `scripts/drivers/playwright_driver.py` (新建)
```python
from playwright.sync_api import sync_playwright, Page, Browser
from playwright_stealth import stealth_sync

class PlaywrightDriver:
    def __init__(self, fingerprint: dict = None):
        self.playwright = sync_playwright().start()
        self.browser = None
        self.page = None
        self.fingerprint = fingerprint or {}
    
    def launch(self, headless: bool = False):
        """启动浏览器，应用反检测配置"""
        self.browser = self.playwright.chromium.launch(
            headless=headless,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-web-security',
                f'--window-size={self.fingerprint.get("resolution", "1920,1080")}',
            ]
        )
        
        context = self.browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent=self.fingerprint.get('user_agent'),
            locale=self.fingerprint.get('locale', 'zh-CN'),
            timezone_id=self.fingerprint.get('timezone', 'Asia/Shanghai'),
        )
        
        self.page = context.new_page()
        
        # 应用 stealth 模式
        stealth_sync(self.page)
        
        # 额外 JS 注入
        self.page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
        """)
        
        return self.page
    
    def close(self):
        if self.browser:
            self.browser.close()
        self.playwright.stop()
```

**验收标准**:
- [ ] 通过 bot.sannysoft.com 检测
- [ ] navigator.webdriver 返回 undefined
- [ ] WebGL/Canvas 指纹一致

#### Step 1.2: 设备指纹管理
**文件**: `scripts/anti_detection/fingerprint_manager.py`
```python
import random
from dataclasses import dataclass

@dataclass
class DeviceFingerprint:
    user_agent: str
    resolution: str
    timezone: str
    locale: str
    webgl_vendor: str
    webgl_renderer: str
    fonts: list

class FingerprintManager:
    """管理设备指纹，确保一致性"""
    
    USER_AGENTS = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        # ... 更多真实 UA
    ]
    
    RESOLUTIONS = [
        '1920,1080', '2560,1440', '1366,768'
    ]
    
    def generate(self) -> DeviceFingerprint:
        """生成一致的设备指纹"""
        return DeviceFingerprint(
            user_agent=random.choice(self.USER_AGENTS),
            resolution=random.choice(self.RESOLUTIONS),
            timezone='Asia/Shanghai',
            locale='zh-CN',
            webgl_vendor='Google Inc.',
            webgl_renderer='ANGLE (NVIDIA, NVIDIA GeForce GTX 1050 Direct3D11)',
            fonts=['Arial', 'Times New Roman', 'Helvetica']
        )
    
    def rotate(self) -> DeviceFingerprint:
        """轮换指纹（用于多账号）"""
        return self.generate()
```

### Phase 2: Page Object 层 (16h)

#### Step 2.1: 页面对象基类
**文件**: `scripts/pages/base_page.py`
```python
from abc import ABC
from playwright.sync_api import Page, expect
from typing import Optional
import logging

logger = logging.getLogger(__name__)

class BasePage(ABC):
    """页面对象基类"""
    
    def __init__(self, page: Page, config: dict):
        self.page = page
        self.config = config
        self.selectors = config.get('selectors', {})
    
    def find(self, selector: str, timeout: int = 5000):
        """安全查找元素，支持重试"""
        try:
            return self.page.locator(selector).first
        except Exception as e:
            logger.warning(f"Element not found: {selector}, error: {e}")
            return None
    
    def click(self, selector: str, force: bool = False):
        """安全点击"""
        element = self.find(selector)
        if element:
            if force:
                element.click(force=True)
            else:
                element.click()
            logger.info(f"Clicked: {selector}")
            return True
        return False
    
    def fill(self, selector: str, value: str):
        """安全填充"""
        element = self.find(selector)
        if element:
            element.fill(value)
            return True
        return False
    
    def wait_for_navigation(self, timeout: int = 10000):
        """等待页面导航完成"""
        self.page.wait_for_load_state('networkidle', timeout=timeout)
    
    def screenshot(self, name: str):
        """截图用于调试"""
        self.page.screenshot(path=f'logs/screenshots/{name}.png')
```

#### Step 2.2: 携程页面实现

**文件**: `scripts/pages/ctrip/login_page.py`
```python
from scripts.pages.base_page import BasePage
import time
import logging

logger = logging.getLogger(__name__)

class CtripLoginPage(BasePage):
    """携程登录页"""
    
    URL = 'https://passport.ctrip.com/user/login'
    
    def navigate(self):
        self.page.goto(self.URL)
        self.wait_for_navigation()
    
    def login_by_qr(self) -> bool:
        """扫码登录"""
        # 切换到扫码登录
        qr_tab = self.find('[data-testid="qr-login-tab"]')
        if qr_tab:
            # 模拟人类点击行为
            self._human_like_click(qr_tab)
            
            # 等待二维码加载
            qr_code = self.find('.qr-code-img', timeout=10000)
            if qr_code:
                logger.info("二维码已加载，请扫码")
                # 等待登录成功（检测跳转）
                return self._wait_for_login_success()
        return False
    
    def _human_like_click(self, element):
        """模拟人类点击（带随机延迟）"""
        # 先移动鼠标到元素
        element.hover()
        time.sleep(random.uniform(0.1, 0.3))
        # 随机微抖动
        element.click()
        time.sleep(random.uniform(0.05, 0.15))
    
    def _wait_for_login_success(self, timeout: int = 120) -> bool:
        """等待登录成功"""
        start = time.time()
        while time.time() - start < timeout:
            if 'ctrip.com' in self.page.url and 'login' not in self.page.url:
                logger.info("登录成功")
                return True
            time.sleep(1)
        return False
    
    def save_cookies(self, filepath: str):
        """保存 cookies"""
        cookies = self.page.context.cookies()
        # 序列化保存
        import pickle
        with open(filepath, 'wb') as f:
            pickle.dump(cookies, f)
    
    def load_cookies(self, filepath: str):
        """加载 cookies"""
        import pickle
        import os
        if os.path.exists(filepath):
            with open(filepath, 'rb') as f:
                cookies = pickle.load(f)
                self.page.context.add_cookies(cookies)
                return True
        return False
```

**文件**: `scripts/pages/ctrip/detail_page.py`
```python
from scripts.pages.base_page import BasePage
from typing import List, Optional
import logging
import time

logger = logging.getLogger(__name__)

class CtripDetailPage(BasePage):
    """携程演出详情页"""
    
    def navigate(self, url: str):
        self.page.goto(url)
        self.wait_for_navigation()
        # 检测是否被风控拦截
        if self._is_blocked():
            raise Exception("被风控拦截，需要验证码")
    
    def _is_blocked(self) -> bool:
        """检测是否触发风控"""
        return 'captcha' in self.page.url or self.find('.captcha-container') is not None
    
    def get_available_dates(self) -> List[dict]:
        """获取可选日期列表"""
        dates = []
        elements = self.page.locator(self.selectors.get('date_list', '.date-item')).all()
        for i, el in enumerate(elements):
            is_available = 'disabled' not in (el.get_attribute('class') or '')
            dates.append({
                'index': i,
                'available': is_available,
                'text': el.inner_text()
            })
        return dates
    
    def select_date(self, priority: List[int]) -> bool:
        """按优先级选择日期"""
        dates = self.get_available_dates()
        for idx in priority:
            if idx <= len(dates) and dates[idx-1]['available']:
                element = self.page.locator(self.selectors.get('date_list')).nth(idx-1)
                self._human_like_click(element)
                time.sleep(0.5)  # 等待加载
                return True
        return False
    
    def get_available_sessions(self) -> List[dict]:
        """获取可选场次"""
        sessions = []
        elements = self.page.locator(self.selectors.get('session_list', '.session-item')).all()
        for i, el in enumerate(elements):
            status = el.locator('.status').inner_text()
            sessions.append({
                'index': i,
                'available': '售罄' not in status,
                'text': el.inner_text()
            })
        return sessions
    
    def select_session(self, priority: List[int]) -> bool:
        """按优先级选择场次"""
        sessions = self.get_available_sessions()
        for idx in priority:
            if idx <= len(sessions) and sessions[idx-1]['available']:
                element = self.page.locator(self.selectors.get('session_list')).nth(idx-1)
                self._human_like_click(element)
                time.sleep(0.5)
                return True
        return False
    
    def get_available_prices(self) -> List[dict]:
        """获取可选票价"""
        prices = []
        elements = self.page.locator(self.selectors.get('price_list', '.price-item')).all()
        for i, el in enumerate(elements):
            is_sold_out = el.locator('.sold-out').count() > 0
            prices.append({
                'index': i,
                'available': not is_sold_out,
                'text': el.inner_text()
            })
        return prices
    
    def select_price(self, priority: List[int]) -> bool:
        """按优先级选择票价"""
        prices = self.get_available_prices()
        for idx in priority:
            if idx <= len(prices) and prices[idx-1]['available']:
                element = self.page.locator(self.selectors.get('price_list')).nth(idx-1)
                self._human_like_click(element)
                time.sleep(0.5)
                return True
        return False
    
    def click_buy(self) -> bool:
        """点击购买按钮"""
        return self.click(self.selectors.get('buy_button', '.buy-btn'))
    
    def _human_like_click(self, element):
        """模拟人类点击"""
        from scripts.anti_detection.behavior_simulator import BehaviorSimulator
        simulator = BehaviorSimulator(self.page)
        simulator.click_element(element)
```

### Phase 3: 行为模拟与反检测 (16h)

#### Step 3.1: 行为模拟器
**文件**: `scripts/anti_detection/behavior_simulator.py`
```python
import random
import math
import time
from typing import List, Tuple
from playwright.sync_api import Page, Locator

class BehaviorSimulator:
    """模拟人类行为（鼠标轨迹、点击节奏等）"""
    
    def __init__(self, page: Page):
        self.page = page
    
    def click_element(self, element: Locator):
        """模拟人类点击元素"""
        # 获取元素位置
        box = element.bounding_box()
        if not box:
            element.click()
            return
        
        # 随机点击位置（避免总点中心）
        x = box['x'] + box['width'] * random.uniform(0.3, 0.7)
        y = box['y'] + box['height'] * random.uniform(0.3, 0.7)
        
        # 生成人类轨迹
        start_x, start_y = self._get_current_mouse_pos()
        trajectory = self._generate_human_trajectory(start_x, start_y, x, y)
        
        # 执行移动
        for point in trajectory:
            self.page.mouse.move(point[0], point[1])
            time.sleep(random.uniform(0.01, 0.03))  # 微延迟
        
        # 随机停顿
        time.sleep(random.uniform(0.05, 0.2))
        
        # 点击
        self.page.mouse.click(x, y)
        
        # 点击后停顿
        time.sleep(random.uniform(0.05, 0.15))
    
    def _get_current_mouse_pos(self) -> Tuple[float, float]:
        """获取当前鼠标位置（如果没有则随机）"""
        # Playwright 不直接支持获取鼠标位置，使用屏幕中心偏随机
        viewport = self.page.viewport_size
        return (
            viewport['width'] * random.uniform(0.4, 0.6),
            viewport['height'] * random.uniform(0.4, 0.6)
        )
    
    def _generate_human_trajectory(
        self, 
        start_x: float, 
        start_y: float, 
        end_x: float, 
        end_y: float
    ) -> List[Tuple[float, float]]:
        """
        生成人类-like 鼠标轨迹
        使用 Bezier 曲线 + 噪声
        """
        distance = math.sqrt((end_x - start_x)**2 + (end_y - start_y)**2)
        steps = int(distance / 10) + 5  # 根据距离确定步数
        
        # 控制点（制造曲线）
        mid_x = (start_x + end_x) / 2 + random.uniform(-50, 50)
        mid_y = (start_y + end_y) / 2 + random.uniform(-50, 50)
        
        trajectory = []
        for t in [i / steps for i in range(steps + 1)]:
            # 二次贝塞尔曲线
            x = (1-t)**2 * start_x + 2*(1-t)*t * mid_x + t**2 * end_x
            y = (1-t)**2 * start_y + 2*(1-t)*t * mid_y + t**2 * end_y
            
            # 添加 Perlin 噪声模拟人类抖动
            noise_x = random.uniform(-2, 2)
            noise_y = random.uniform(-2, 2)
            
            trajectory.append((x + noise_x, y + noise_y))
        
        return trajectory
    
    def simulate_reading_time(self, base_time: float = 1.0):
        """模拟阅读/思考时间"""
        time.sleep(base_time * random.uniform(0.8, 1.5))
    
    def random_scroll(self):
        """随机滚动"""
        scroll_amount = random.randint(100, 500)
        self.page.mouse.wheel(0, scroll_amount)
        time.sleep(random.uniform(0.2, 0.5))
```

#### Step 3.2: 代理池轮换
**文件**: `scripts/anti_detection/proxy_rotator.py`
```python
import random
from typing import List, Optional
from dataclasses import dataclass

@dataclass
class Proxy:
    host: str
    port: int
    username: Optional[str]
    password: Optional[str]
    provider: str  # 代理提供商

class ProxyRotator:
    """代理池管理"""
    
    def __init__(self):
        self.proxies: List[Proxy] = []
        self.current_index = 0
        self.failed_proxies: set = set()
    
    def add_proxy(self, proxy: Proxy):
        self.proxies.append(proxy)
    
    def load_from_file(self, filepath: str):
        """从文件加载代理列表"""
        import json
        with open(filepath, 'r') as f:
            data = json.load(f)
            for p in data.get('proxies', []):
                self.add_proxy(Proxy(**p))
    
    def get_next(self) -> Optional[Proxy]:
        """获取下一个可用代理"""
        available = [p for p in self.proxies if p.host not in self.failed_proxies]
        if not available:
            return None
        
        proxy = random.choice(available)  # 随机选择而非轮询
        return proxy
    
    def mark_failed(self, proxy: Proxy):
        """标记代理为失败"""
        self.failed_proxies.add(proxy.host)
    
    def get_playwright_proxy_config(self, proxy: Proxy) -> dict:
        """转换为 Playwright 代理配置"""
        config = {
            'server': f'http://{proxy.host}:{proxy.port}'
        }
        if proxy.username and proxy.password:
            config['username'] = proxy.username
            config['password'] = proxy.password
        return config
```

### Phase 4: 验证码处理 (12h)

#### Step 4.1: 第三方打码服务
**文件**: `scripts/captcha_solvers/third_party/two_captcha.py`
```python
import requests
import base64
import time
from typing import Optional

class TwoCaptchaSolver:
    """2Captcha 打码服务集成"""
    
    API_URL = 'http://2captcha.com'
    
    def __init__(self, api_key: str):
        self.api_key = api_key
    
    def solve_slider(self, image_base64: str) -> Optional[str]:
        """
        解决滑块验证码
        返回滑块需要移动的距离
        """
        # 提交任务
        response = requests.post(
            f'{self.API_URL}/in.php',
            data={
                'key': self.api_key,
                'method': 'base64',
                'body': image_base64,
                'json': 1,
                'textinstructions': 'Find the slider position'
            }
        )
        
        result = response.json()
        if result.get('status') != 1:
            return None
        
        captcha_id = result.get('request')
        
        # 等待结果
        for _ in range(30):  # 最多等待 30 次
            time.sleep(5)
            
            response = requests.get(
                f'{self.API_URL}/res.php',
                params={
                    'key': self.api_key,
                    'action': 'get',
                    'id': captcha_id,
                    'json': 1
                }
            )
            
            result = response.json()
            if result.get('status') == 1:
                return result.get('request')  # 返回距离
            
            if result.get('request') != 'CAPCHA_NOT_READY':
                return None
        
        return None
    
    def solve_click_captcha(self, image_base64: str, instructions: str) -> Optional[str]:
        """解决点击类验证码（点选文字等）"""
        response = requests.post(
            f'{self.API_URL}/in.php',
            data={
                'key': self.api_key,
                'method': 'base64',
                'body': image_base64,
                'textinstructions': instructions,
                'json': 1
            }
        )
        # ... 类似等待逻辑
```

#### Step 4.2: 滑块验证码本地处理
**文件**: `scripts/captcha_solvers/slider_solver.py`
```python
import cv2
import numpy as np
from typing import Optional, Tuple
import base64
from io import BytesIO
from PIL import Image

class LocalSliderSolver:
    """本地滑块验证码识别（基于 OpenCV）"""
    
    def __init__(self):
        self.debug = False
    
    def solve(self, background_base64: str, slider_base64: str) -> Optional[int]:
        """
        识别滑块位置
        返回需要滑动的距离（像素）
        """
        # 解码图片
        bg_img = self._base64_to_cv2(background_base64)
        slider_img = self._base64_to_cv2(slider_base64)
        
        # 转换为灰度图
        bg_gray = cv2.cvtColor(bg_img, cv2.COLOR_BGR2GRAY)
        slider_gray = cv2.cvtColor(slider_img, cv2.COLOR_BGR2GRAY)
        
        # 模板匹配
        result = cv2.matchTemplate(bg_gray, slider_gray, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
        
        if max_val < 0.5:  # 置信度太低
            return None
        
        return max_loc[0]
    
    def _base64_to_cv2(self, base64_str: str) -> np.ndarray:
        """Base64 转 OpenCV 图片"""
        img_data = base64.b64decode(base64_str)
        nparr = np.frombuffer(img_data, np.uint8)
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    def generate_trajectory(self, distance: int) -> list:
        """
        生成人类-like 滑动轨迹
        使用改进的物理模型
        """
        trajectory = []
        current = 0
        
        # 参数
        v = 0  # 速度
        t = 0.2  # 时间间隔
        
        while current < distance:
            # 根据剩余距离动态调整加速度
            remaining = distance - current
            
            if remaining > distance * 0.6:
                a = random.uniform(2, 3)  # 加速阶段
            elif remaining > distance * 0.2:
                a = random.uniform(-1, 1)  # 匀速阶段
            else:
                a = random.uniform(-3, -2)  # 减速阶段
            
            # 添加随机噪声模拟人类不稳定
            a += random.uniform(-0.5, 0.5)
            
            v = max(0, v + a * t)  # 速度不能为负
            move = v * t + 0.5 * a * t * t
            
            # 添加微抖动
            jitter = random.uniform(-1, 1)
            
            current += move
            trajectory.append(round(move + jitter))
        
        # 确保最终位置准确
        total = sum(trajectory)
        if total != distance:
            trajectory.append(distance - total)
        
        return trajectory
```

### Phase 5: 平台适配器 (12h)

**文件**: `scripts/platform_adapters/ctrip_adapter.py`
```python
from scripts.platform_adapters.base_adapter import PlatformAdapter
from scripts.pages.ctrip.login_page import CtripLoginPage
from scripts.pages.ctrip.detail_page import CtripDetailPage
from scripts.anti_detection.behavior_simulator import BehaviorSimulator
from scripts.captcha_solvers.slider_solver import LocalSliderSolver
from playwright.sync_api import Page
import logging
import time
import os

logger = logging.getLogger(__name__)

class CtripAdapter(PlatformAdapter):
    """携程平台适配器"""
    
    def __init__(self, config: dict, page: Page):
        super().__init__(config, page)
        self.login_page = CtripLoginPage(page, config)
        self.detail_page = CtripDetailPage(page, config)
        self.behavior = BehaviorSimulator(page)
        self.captcha_solver = LocalSliderSolver()
        self.cookie_file = f"cookies/ctrip_{config.get('account_id', 'default')}.pkl"
    
    def login(self) -> bool:
        """执行登录"""
        # 尝试加载已有 cookies
        if os.path.exists(self.cookie_file):
            logger.info("尝试加载已有 cookies")
            if self.login_page.load_cookies(self.cookie_file):
                # 验证登录状态
                self.page.goto('https://my.ctrip.com/')
                if 'login' not in self.page.url:
                    logger.info("Cookie 登录成功")
                    return True
        
        # 扫码登录
        self.login_page.navigate()
        if self.login_page.login_by_qr():
            # 保存 cookies
            os.makedirs('cookies', exist_ok=True)
            self.login_page.save_cookies(self.cookie_file)
            return True
        
        return False
    
    def navigate_to_event(self, event_url: str) -> bool:
        """导航到演出页面"""
        try:
            self.detail_page.navigate(event_url)
            return True
        except Exception as e:
            logger.error(f"导航失败: {e}")
            # 可能是验证码拦截
            if self._handle_captcha():
                return self.navigate_to_event(event_url)
            return False
    
    def select_date(self, date_priority: list) -> bool:
        """选择日期"""
        self.behavior.simulate_reading_time(0.5)
        return self.detail_page.select_date(date_priority)
    
    def select_session(self, session_priority: list) -> bool:
        """选择场次"""
        self.behavior.simulate_reading_time(0.3)
        return self.detail_page.select_session(session_priority)
    
    def select_price(self, price_priority: list) -> bool:
        """选择票价"""
        self.behavior.simulate_reading_time(0.3)
        return self.detail_page.select_price(price_priority)
    
    def set_ticket_count(self, count: int) -> bool:
        """设置票数（携程通常在选票价时已确定）"""
        # 如需要调整数量，在此实现
        return True
    
    def select_viewers(self, viewer_indices: list) -> bool:
        """选择观影人"""
        # 点击选择观影人
        for idx in viewer_indices:
            selector = f'{self.config.get("selectors", {}).get("viewer_list", ".viewer-item")}:nth-child({idx})'
            element = self.page.locator(selector)
            self.behavior.click_element(element)
            time.sleep(random.uniform(0.1, 0.3))
        return True
    
    def submit_order(self) -> bool:
        """提交订单"""
        # 勾选协议（如需要）
        agreement = self.page.locator('.agreement-checkbox')
        if agreement.count() > 0:
            self.behavior.click_element(agreement)
        
        # 提交订单
        submit_btn = self.page.locator(self.config.get('selectors', {}).get('submit_button', '.submit-btn'))
        self.behavior.click_element(submit_btn)
        
        # 等待跳转
        time.sleep(2)
        return 'pay' in self.page.url or 'order' in self.page.url
    
    def check_order_success(self) -> bool:
        """检查订单是否成功"""
        # 检查是否跳转到支付页面
        if 'pay' in self.page.url:
            logger.info("订单提交成功，跳转到支付页面")
            return True
        
        # 检查是否成功页面
        success_indicator = self.page.locator('.order-success')
        if success_indicator.count() > 0:
            return True
        
        return False
    
    def _handle_captcha(self) -> bool:
        """处理验证码"""
        # 检测验证码类型
        slider = self.page.locator('.captcha-slider')
        if slider.count() > 0:
            logger.info("检测到滑块验证码")
            # 获取验证码图片
            # ... 截图并识别
            # distance = self.captcha_solver.solve(bg_base64, slider_base64)
            # if distance:
            #     self._slide_captcha(slider, distance)
            #     return True
            return False  # 暂不自动处理
        
        return False
    
    def _slide_captcha(self, slider, distance: int):
        """执行滑块拖动"""
        trajectory = self.captcha_solver.generate_trajectory(distance)
        
        box = slider.bounding_box()
        self.page.mouse.move(box['x'], box['y'])
        self.page.mouse.down()
        
        for move in trajectory:
            self.page.mouse.move(box['x'] + move, box['y'] + random.uniform(-2, 2))
            time.sleep(random.uniform(0.01, 0.03))
        
        self.page.mouse.up()
```

### Phase 6: 主程序集成 (8h)

**文件**: `scripts/core/ticket_bot.py`
```python
import logging
import time
from typing import Optional
from playwright.sync_api import sync_playwright

from scripts.drivers.playwright_driver import PlaywrightDriver
from scripts.anti_detection.fingerprint_manager import FingerprintManager
from scripts.anti_detection.proxy_rotator import ProxyRotator
from scripts.platform_adapters.ctrip_adapter import CtripAdapter

logger = logging.getLogger(__name__)

class TicketBot:
    """抢票机器人主控"""
    
    def __init__(self, config: dict):
        self.config = config
        self.platform = config.get('platform', 'ctrip')
        self.platform_config = config['platforms'][self.platform]
        self.driver = None
        self.adapter = None
        self.fingerprint_manager = FingerprintManager()
        self.proxy_rotator = ProxyRotator()
    
    def initialize(self):
        """初始化环境"""
        # 生成设备指纹
        fingerprint = self.fingerprint_manager.generate()
        
        # 获取代理
        proxy = self.proxy_rotator.get_next()
        
        # 启动驱动
        self.driver = PlaywrightDriver(fingerprint)
        page = self.driver.launch(headless=False)  # 抢票需要可视化
        
        # 创建适配器
        if self.platform == 'ctrip':
            self.adapter = CtripAdapter(self.platform_config, page)
        # elif self.platform == 'damai':
        #     self.adapter = DamaiAdapter(...)
        
        logger.info(f"已初始化 {self.platform} 适配器")
    
    def run(self, max_retries: int = 100):
        """执行抢票流程"""
        if not self.adapter:
            self.initialize()
        
        # 登录
        logger.info("开始登录...")
        if not self.adapter.login():
            logger.error("登录失败")
            return False
        
        # 导航到演出页面
        event_url = self.platform_config['ticket_config']['target_url']
        logger.info(f"导航到演出页面: {event_url}")
        if not self.adapter.navigate_to_event(event_url):
            logger.error("导航失败")
            return False
        
        # 抢票循环
        retry_count = 0
        while retry_count < max_retries:
            retry_count += 1
            logger.info(f"第 {retry_count} 次尝试...")
            
            try:
                # 选票流程
                if not self._select_tickets():
                    time.sleep(self.platform_config['ticket_config'].get('retry_interval', 3))
                    continue
                
                # 提交订单
                if self.adapter.submit_order():
                    if self.adapter.check_order_success():
                        logger.info("抢票成功！")
                        return True
                
            except Exception as e:
                logger.error(f"抢票异常: {e}", exc_info=True)
            
            time.sleep(self.platform_config['ticket_config'].get('retry_interval', 3))
        
        logger.warning(f"达到最大重试次数 {max_retries}，抢票结束")
        return False
    
    def _select_tickets(self) -> bool:
        """选票流程"""
        ticket_config = self.platform_config['ticket_config']
        
        # 选择日期
        if not self.adapter.select_date(ticket_config.get('date', [1])):
            return False
        
        # 选择场次
        if not self.adapter.select_session(ticket_config.get('sess', [1])):
            return False
        
        # 选择票价
        if not self.adapter.select_price(ticket_config.get('price', [1])):
            return False
        
        return True
    
    def cleanup(self):
        """清理资源"""
        if self.driver:
            self.driver.close()

# 入口
def main():
    import json
    
    with open('config/platform_config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    bot = TicketBot(config)
    try:
        success = bot.run()
        print(f"抢票结果: {'成功' if success else '失败'}")
    finally:
        bot.cleanup()

if __name__ == '__main__':
    main()
```

### Phase 7: 测试与调优 (8h)

1. **反检测验证**（2h）
   - 通过 bot.sannysoft.com 检测
   - 通过 fingerprintjs 检测
   - 手动访问携程测试是否触发验证码

2. **功能测试**（4h）
   - 单元测试：Page Object 各方法
   - 集成测试：完整流程
   - 压力测试：多账号并发

3. **风控调优**（2h）
   - 根据测试结果调整行为模拟参数
   - 优化代理池策略
   - 调整重试间隔

---

## 交付物清单

| 交付物 | 路径 | 说明 |
|-------|------|------|
| Playwright 驱动 | `scripts/drivers/playwright_driver.py` | 反检测浏览器驱动 |
| 设备指纹管理 | `scripts/anti_detection/fingerprint_manager.py` | 多账号指纹隔离 |
| 行为模拟器 | `scripts/anti_detection/behavior_simulator.py` | 人类行为模拟 |
| Page Object 层 | `scripts/pages/ctrip/` | 携程页面封装 |
| 平台适配器 | `scripts/platform_adapters/ctrip_adapter.py` | 携程业务逻辑 |
| 验证码处理 | `scripts/captcha_solvers/` | 本地+第三方方案 |
| 主控程序 | `scripts/core/ticket_bot.py` | 抢票流程编排 |
| 配置文件 | `config/platform_config.json` | 携程平台配置 |

---

## 验收标准

### 反检测能力
- [ ] 通过 bot.sannysoft.com 所有检测（除 WebGL vendor 等非关键项）
- [ ] navigator.webdriver 返回 undefined
- [ ] Canvas/WebGL 指纹一致性
- [ ] 鼠标轨迹通过行为生物特征分析（人工观察）

### 功能正确性
- [ ] 扫码登录成功率 > 90%
- [ ] Cookie 持久化工作正常
- [ ] 日期/场次/票价选择正确
- [ ] 订单提交流程完整

### 风控对抗
- [ ] 单账号运行 30 分钟不触发封号
- [ ] 代理轮换正常工作
- [ ] 验证码处理有 fallback 机制

### 代码质量
- [ ] 单元测试覆盖率 > 70%
- [ ] Page Object 模式正确实现
- [ ] 日志完整可追溯

---

## 预估工作量（修订版）

| 阶段 | 工时 | 说明 |
|------|------|------|
| Phase 0: 法律审查 | 2h | 风险评估与用户确认 |
| Phase 1: Playwright 迁移 | 16h | 驱动层重构 |
| Phase 2: Page Object 层 | 16h | 页面抽象封装 |
| Phase 3: 行为模拟 | 16h | 反检测核心 |
| Phase 4: 验证码处理 | 12h | 本地+第三方服务 |
| Phase 5: 平台适配器 | 12h | 携程业务实现 |
| Phase 6: 集成 | 8h | 主程序与配置 |
| Phase 7: 测试调优 | 8h | 验证与优化 |
| **缓冲 20%** | **18h** | 技术风险缓冲 |
| **总计** | **~78-100h** | |

---

## 风险与缓解（修订版）

| 风险 | 严重度 | 缓解措施 | 负责人 |
|-----|-------|---------|-------|
| 携程风控升级 | 高 | 设计可替换的驱动层；监控风控变化 | 架构师 |
| 法律合规问题 | 高 | 咨询法务；限制使用范围；免责声明 | PM |
| 第三方服务故障 | 中 | 多服务商备份；本地方案 fallback | 开发 |
| 网页结构变更 | 中 | Page Object 封装；配置化选择器 | 开发 |
| 代理 IP 质量差 | 中 | 多供应商；质量检测；自动切换 | 运维 |

---

## ADR (修订版)

### Decision
采用 **Playwright + Page Object + 专业反检测方案** 实现携程支持

### Drivers
1. 携程风控级别高，需要生产级反检测能力
2. 长期维护考虑，Playwright 是 Selenium 的继任者
3. 代码可维护性要求，需要分层架构

### Alternatives considered
- **undetected-chromedriver**: 备选方案，如 Playwright 风控效果不佳可切换
- **Puppeteer**: Node.js 生态，与 Python 项目不兼容
- **保持 Selenium**: 反检测能力不足

### Why chosen
- Playwright 默认反检测更强
- stealth 插件生态成熟
- 自动等待机制减少代码复杂度

### Consequences
- 需要重写驱动层（16h）
- 团队需要学习 Playwright API
- 长期维护成本降低

### Follow-ups
- 监控携程风控变化
- 考虑 undetected-chromedriver 作为备选
- 评估第三方打码服务投入产出比
