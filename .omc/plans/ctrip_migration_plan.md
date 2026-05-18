# 携程平台抢票脚本迁移计划

## RALPLAN-DR 结构摘要

### 原则 (Principles)
1. **配置驱动架构** - 复用现有 platform_config.json 结构，最小化侵入式修改
2. **平台抽象分层** - 将平台特定逻辑（DOM选择器、页面流程）与通用抢票引擎分离
3. **防御性编程** - 携程反爬机制严格，必须实现重试、随机延迟、指纹伪装
4. **渐进式迁移** - 先实现核心购票流程，再添加高级功能（多账号、代理池）
5. **可观测性** - 详细日志记录每个步骤，便于调试和监控

### 决策驱动因素 (Decision Drivers)
1. **DOM 结构差异** - 携程使用现代化前端框架（React/Vue），元素定位策略完全不同
2. **页面流程差异** - 携程购票是多页面跳转流程，大麦是单页面应用
3. **反爬机制强度** - 携程有更严格的 WebDriver 检测和行为分析

### 可行方案对比

#### Option A: 扩展现有 Concert 类
在 ticket_script.py 中添加携程特定方法，复用现有 Selenium 驱动逻辑
- **Pros**: 改动最小，快速原型
- **Cons**: 代码耦合度高，难以维护多平台差异

#### Option B: 抽象平台适配器层 (推荐)
创建 PlatformAdapter 抽象基类，每个平台实现特定适配器
- **Pros**: 清晰分离平台逻辑，易于测试和扩展新平台
- **Cons**: 需要重构现有代码，前期工作量较大

#### Option C: Playwright 替换 Selenium
使用 Playwright 替代 Selenium，利用其更强的反检测能力
- **Pros**: 更好的反爬绕过，自动等待机制
- **Cons**: 需要完全重写驱动层，学习成本高

**选择**: Option B（平台适配器层）。理由：
- 现有代码已经是多平台配置驱动，Option B 符合既有架构方向
- 可以在保持 Selenium 的同时，为未来 Playwright 迁移预留接口
- 风险可控，可以渐进式重构而非大爆炸式重写

---

## 需求摘要

### 目标
将 DamaiHelper 抢票脚本扩展支持 **携程 (Ctrip)** 平台购票，实现：
1. 登录认证（支持 Cookie 保存/加载）
2. 选票流程（日期、场次、票价选择）
3. 订单确认与提交
4. 多账号支持
5. 验证码处理

### 携程平台特点分析
- **URL结构**: tickets.ctrip.com 子域名
- **购票流程**: 列表页 → 详情页 → 选座/选票页 → 订单页 → 支付页（多页面跳转）
- **登录方式**: 手机号+验证码 / 扫码 / 账号密码
- **反爬机制**: WebDriver检测、行为分析、滑块验证码、IP限制

---

## 架构设计

### 新增/修改文件

```
scripts/
├── platform_adapters/
│   ├── __init__.py
│   ├── base_adapter.py        # 抽象基类
│   ├── damai_adapter.py       # 大麦适配器（从现有代码提取）
│   └── ctrip_adapter.py       # 携程适配器（新建）
├── drivers/
│   ├── __init__.py
│   ├── selenium_driver.py     # 现有，增强反检测
│   └── stealth_options.py     # 浏览器指纹伪装配置
├── captcha_solvers/
│   ├── __init__.py
│   └── slider_captcha.py      # 滑块验证码处理
config/
└── platform_config.json       # 添加 ctrip 配置
```

---

## 实施步骤

### Phase 1: 基础设施 (Step 1-3)

#### Step 1: 创建平台适配器抽象基类
**文件**: `scripts/platform_adapters/base_adapter.py`
```python
from abc import ABC, abstractmethod
from selenium.webdriver.remote.webdriver import WebDriver

class PlatformAdapter(ABC):
    def __init__(self, config: dict, driver: WebDriver):
        self.config = config
        self.driver = driver
        self.platform_name = config['platform_name']
    
    @abstractmethod
    def login(self) -> bool:
        """执行登录，返回是否成功"""
        pass
    
    @abstractmethod
    def navigate_to_event(self, event_url: str) -> bool:
        """导航到活动页面"""
        pass
    
    @abstractmethod
    def select_date(self, date_priority: list) -> bool:
        """选择日期，按优先级尝试"""
        pass
    
    @abstractmethod
    def select_session(self, session_priority: list) -> bool:
        """选择场次"""
        pass
    
    @abstractmethod
    def select_price(self, price_priority: list) -> bool:
        """选择票价档位"""
        pass
    
    @abstractmethod
    def set_ticket_count(self, count: int) -> bool:
        """设置购票数量"""
        pass
    
    @abstractmethod
    def select_viewers(self, viewer_indices: list) -> bool:
        """选择观影人"""
        pass
    
    @abstractmethod
    def submit_order(self) -> bool:
        """提交订单"""
        pass
    
    @abstractmethod
    def check_order_success(self) -> bool:
        """检查订单是否成功创建"""
        pass
```

**验收标准**:
- [ ] 抽象基类定义完整，包含所有必要方法
- [ ] 类型注解完整
- [ ] 文档字符串清晰说明每个方法的职责

---

#### Step 2: 增强 Selenium 驱动反检测能力
**文件**: `scripts/drivers/stealth_options.py` (新建)
```python
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

def get_stealth_options():
    """获取反检测浏览器配置"""
    options = Options()
    
    # 基础反检测
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    # 禁用 WebDriver 属性
    options.add_argument("--disable-web-security")
    options.add_argument("--disable-features=IsolateOrigins,site-per-process")
    
    # 用户代理
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.0")
    
    # 窗口大小（避免 headless 检测）
    options.add_argument("--window-size=1920,1080")
    
    # 禁用图片/CSS 加速加载
    prefs = {
        "profile.managed_default_content_settings.images": 2,
        "profile.managed_default_content_settings.stylesheet": 2,
    }
    options.add_experimental_option("prefs", prefs)
    
    return options

def patch_webdriver(driver):
    """执行 JS 补丁进一步隐藏自动化痕迹"""
    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            window.chrome = { runtime: {} };
        '''
    })
    return driver
```

**文件**: `scripts/drivers/selenium_driver.py` (修改)
- 集成 stealth_options
- 添加重试机制
- 添加随机延迟装饰器

**验收标准**:
- [ ] navigator.webdriver 返回 undefined
- [ ] 可以通过基本的 WebDriver 检测测试 (https://bot.sannysoft.com/)

---

#### Step 3: 重构大麦逻辑为适配器
**文件**: `scripts/platform_adapters/damai_adapter.py`
- 从 `ticket_script.py` 提取 Concert 类逻辑
- 实现 PlatformAdapter 接口
- 保留原有 Cookie 管理、选票逻辑

**验收标准**:
- [ ] 大麦功能与原脚本完全一致
- [ ] 通过手动测试验证

---

### Phase 2: 携程适配器实现 (Step 4-8)

#### Step 4: 携程平台配置
**文件**: `config/platform_config.json` (修改)
添加 ctrip 配置段：
```json
{
  "ctrip": {
    "platform_name": "携程",
    "login": {
      "method": "scan",
      "login_url": "https://passport.ctrip.com/user/login",
      "qr_code": true
    },
    "ticket_config": {
      "target_url": "https://tickets.ctrip.com/shows/*.html",
      "auto_buy": true,
      "retry_interval": 3,
      "price": [1, 2, 3],
      "sess": [1, 2]
    },
    "selectors": {
      "login_button": "[data-testid='login-btn']",
      "date_list": ".date-selector .date-item",
      "session_list": ".session-selector .session-item",
      "price_list": ".price-selector .price-item",
      "buy_button": ".buy-btn",
      "viewer_list": ".viewer-selector .viewer-item",
      "submit_button": ".submit-order-btn"
    },
    "captcha": {
      "enabled": true,
      "method": "slider",
      "slider_selector": ".captcha-slider"
    }
  }
}
```

**验收标准**:
- [ ] JSON 结构有效
- [ ] 包含所有必要配置项

---

#### Step 5: 携程登录模块
**文件**: `scripts/platform_adapters/ctrip_adapter.py` - `login()` 方法

实现流程：
1. 访问携程登录页
2. 支持扫码登录（类似大麦）
3. Cookie 保存到 `ctrip_cookies.pkl`
4. 加载时设置 domain 为 `.ctrip.com`

**关键差异**:
- 携程登录后可能跳转到多个子域名
- 需要处理登录后的重定向

**验收标准**:
- [ ] 扫码登录成功
- [ ] Cookie 正确保存和加载
- [ ] 登录状态能维持

---

#### Step 6: 携程选票模块
**文件**: `scripts/platform_adapters/ctrip_adapter.py` - 选票相关方法

实现流程：
1. `navigate_to_event()`: 访问活动详情页
2. `select_date()`: 点击日期选项
3. `select_session()`: 选择场次
4. `select_price()`: 选择票价档位
5. `set_ticket_count()`: 设置数量（如果页面支持）

**关键差异**:
- 携程可能是单页面应用或页面跳转，需要检测当前 URL
- 元素选择器需要实际页面分析
- 可能需要等待 AJAX 加载

**验收标准**:
- [ ] 能正确选择日期、场次、票价
- [ ] 处理缺货/售罄状态
- [ ] 正确处理即将开抢状态

---

#### Step 7: 携程订单确认模块
**文件**: `scripts/platform_adapters/ctrip_adapter.py` - `select_viewers()` / `submit_order()`

实现流程：
1. 点击购买按钮后，等待跳转到订单页
2. 选择观影人（如果尚未预选）
3. 提交订单
4. 检测是否成功跳转到支付页

**关键差异**:
- 携程可能需要预先维护常用观影人
- 订单提交后可能有二次确认

**验收标准**:
- [ ] 能选择观影人
- [ ] 订单提交成功
- [ ] 正确检测订单创建成功

---

#### Step 8: 滑块验证码处理
**文件**: `scripts/captcha_solvers/slider_captcha.py`

```python
import random
from selenium.webdriver.common.action_chains import ActionChains

class SliderCaptchaSolver:
    def __init__(self, driver):
        self.driver = driver
    
    def solve(self, slider_selector: str, track_distance: int):
        """
        模拟人类拖动滑块
        track_distance: 需要拖动的距离（像素）
        """
        slider = self.driver.find_element_by_css_selector(slider_selector)
        
        # 生成随机轨迹（先快后慢，有波动）
        track = self._generate_track(track_distance)
        
        # 执行拖动
        ActionChains(self.driver).click_and_hold(slider).perform()
        for x in track:
            ActionChains(self.driver).move_by_offset(xoffset=x, yoffset=0).perform()
        ActionChains(self.driver).release().perform()
    
    def _generate_track(self, distance: int) -> list:
        """生成人类-like 的移动轨迹"""
        track = []
        current = 0
        mid = distance * 3 / 4
        t = 0.2
        v = 0
        
        while current < distance:
            if current < mid:
                a = 2  # 加速
            else:
                a = -3  # 减速
            
            v0 = v
            v = v0 + a * t
            move = v0 * t + 0.5 * a * t * t
            current += move
            track.append(round(move))
        
        return track
```

**验收标准**:
- [ ] 滑块能成功通过验证
- [ ] 轨迹模拟人类行为

---

### Phase 3: 集成与测试 (Step 9-10)

#### Step 9: 主程序集成
**文件**: `scripts/main.py` (修改)
```python
from platform_adapters.damai_adapter import DamaiAdapter
from platform_adapters.ctrip_adapter import CtripAdapter

def get_adapter(platform: str, config: dict, driver):
    adapters = {
        'damai': DamaiAdapter,
        'taopiaopiao': TaopiaopiaoAdapter,
        'binwandao': BinwandaoAdapter,
        'ctrip': CtripAdapter,
    }
    return adapters[platform](config, driver)

def main():
    config = load_config()
    platform = config.get('platform', 'damai')
    platform_config = config['platforms'][platform]
    
    driver = create_stealth_driver()
    adapter = get_adapter(platform, platform_config, driver)
    
    # 执行抢票流程
    adapter.login()
    adapter.navigate_to_event(platform_config['ticket_config']['target_url'])
    # ... 后续流程
```

**验收标准**:
- [ ] 能通过配置切换平台
- [ ] 各平台流程独立运行

---

#### Step 10: 测试验证
**文件**: `tests/test_ctrip_adapter.py` (新建)

测试用例：
1. 单元测试：各方法独立测试（使用 mock driver）
2. 集成测试：完整流程测试（在测试环境运行）

**验收标准**:
- [ ] 单元测试覆盖率 > 60%
- [ ] 手动测试通过至少一个真实演出

---

## 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 携程 DOM 频繁变更 | 高 | 使用相对稳定的属性选择器；添加元素等待机制；配置化选择器 |
| 反爬机制升级 | 高 | 实现指纹伪装；随机延迟；代理池轮换；人机行为模拟 |
| 验证码无法自动通过 | 中 | 集成第三方打码服务；提供手动介入机制 |
| 页面加载超时 | 中 | 增加显式等待；实现重试逻辑 |
| 多账号 Cookie 冲突 | 低 | 按账号隔离 Cookie 文件 |

---

## 验收标准汇总

### 功能性
- [ ] 携程扫码登录成功
- [ ] 选票流程（日期→场次→票价）正确执行
- [ ] 订单提交成功并跳转到支付页
- [ ] 多账号支持正常工作

### 可靠性
- [ ] 网络异常时能自动重试
- [ ] 验证码能正确处理或提示用户
- [ ] 反检测机制能有效绕过基础检测

### 可维护性
- [ ] 代码符合 PEP8 规范
- [ ] 新增平台只需实现 Adapter 接口
- [ ] 配置与代码分离

---

## ADR (Architecture Decision Record)

### Decision
采用 **平台适配器模式 (Platform Adapter Pattern)** 实现携程支持

### Drivers
1. 需要支持多个异构票务平台
2. 各平台 DOM 结构、页面流程差异大
3. 现有代码已经是配置驱动设计

### Alternatives considered
- **Option A (直接修改)**: 拒绝，耦合度高
- **Option C (Playwright)**: 暂缓，学习成本高，可作为 v2 考虑

### Why chosen
- 符合开闭原则：新增平台不修改现有代码
- 与现有配置架构一致
- 风险可控，渐进式实施

### Consequences
- 需要重构现有大麦代码到 Adapter
- 短期内工作量较大
- 长期维护成本降低

### Follow-ups
- 监控携程页面变更，及时更新选择器配置
- 考虑引入 Playwright 作为备选驱动

---

## 预估工作量

| 阶段 | 工时 |
|------|------|
| Phase 1: 基础设施 | 4h |
| Phase 2: 携程适配器 | 6h |
| Phase 3: 集成测试 | 2h |
| **总计** | **12h** |
