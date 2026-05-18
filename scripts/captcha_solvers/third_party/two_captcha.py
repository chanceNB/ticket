"""2Captcha API 集成模块.

提供与 2Captcha 打码服务的集成，支持多种验证码类型：
- 滑块验证码
- 点击验证码
- 图像识别验证码

文档参考: https://2captcha.com/2captcha-api
"""

import base64
import logging
import time
from typing import Optional

import requests

logger = logging.getLogger(__name__)


class TwoCaptchaSolver:
    """2Captcha 打码服务客户端.

    提供与 2Captcha API 的完整集成，支持提交验证码任务、
    查询结果和处理各种验证码类型。

    Attributes:
        api_key: 2Captcha API 密钥.
        api_url: API 基础 URL.
        default_timeout: 默认等待结果超时时间（秒）.
        poll_interval: 轮询结果间隔（秒）.

    Example:
        >>> solver = TwoCaptchaSolver(api_key="your_api_key")
        >>> result = solver.solve_slider(bg_base64, slider_base64)
        >>> if result:
        ...     print(f"滑块距离: {result}")
    """

    API_URL = "http://2captcha.com"
    DEFAULT_TIMEOUT = 120  # 默认超时 2 分钟
    POLL_INTERVAL = 5  # 轮询间隔 5 秒

    def __init__(
        self,
        api_key: str,
        timeout: int = DEFAULT_TIMEOUT,
        poll_interval: int = POLL_INTERVAL,
    ):
        """初始化 2Captcha 客户端.

        Args:
            api_key: 2Captcha API 密钥.
            timeout: 等待结果的最大超时时间（秒），默认 120.
            poll_interval: 轮询结果间隔（秒），默认 5.
        """
        self.api_key = api_key
        self.timeout = timeout
        self.poll_interval = poll_interval
        self._session = requests.Session()

    def solve_slider(
        self,
        background_base64: str,
        slider_base64: str,
        instructions: str = "Find the slider position",
    ) -> Optional[str]:
        """解决滑块验证码.

        提交滑块验证码图片到 2Captcha 服务，返回滑块需要移动的距离。

        Args:
            background_base64: 背景图的 Base64 编码.
            slider_base64: 滑块图的 Base64 编码.
            instructions: 给打码工人的说明文字.

        Returns:
            滑块需要移动的距离（像素），失败返回 None.
        """
        # 构造复合图片（2Captcha 格式要求）
        combined_image = self._combine_slider_images(
            background_base64, slider_base64
        )

        return self._submit_and_wait(
            method="base64",
            body=combined_image,
            textinstructions=instructions,
        )

    def solve_click_captcha(
        self,
        image_base64: str,
        instructions: str,
    ) -> Optional[str]:
        """解决点击类验证码.

        适用于点选文字、点击特定物体等验证码类型。

        Args:
            image_base64: 验证码图片的 Base64 编码.
            instructions: 点击指令，如 "点击所有包含红绿灯的图片".

        Returns:
            点击坐标，格式为 "x1,y1|x2,y2"，失败返回 None.
        """
        return self._submit_and_wait(
            method="base64",
            body=image_base64,
            textinstructions=instructions,
        )

    def solve_normal_captcha(
        self,
        image_base64: str,
        phrase: bool = False,
        numeric: bool = False,
    ) -> Optional[str]:
        """解决普通图片验证码.

        适用于简单的字符识别验证码。

        Args:
            image_base64: 验证码图片的 Base64 编码.
            phrase: 是否包含多个单词，默认 False.
            numeric: 是否只包含数字，默认 False.

        Returns:
            识别出的验证码文本，失败返回 None.
        """
        params: dict = {
            "method": "base64",
            "body": image_base64,
        }

        if phrase:
            params["phrase"] = "1"
        if numeric:
            params["numeric"] = "1"

        return self._submit_and_wait(**params)

    def solve_recaptcha_v2(
        self,
        site_key: str,
        page_url: str,
        invisible: bool = False,
    ) -> Optional[str]:
        """解决 reCAPTCHA v2.

        Args:
            site_key: reCAPTCHA 的 site key.
            page_url: 包含验证码的页面 URL.
            invisible: 是否为 invisible reCAPTCHA，默认 False.

        Returns:
            g-recaptcha-response token，失败返回 None.
        """
        params: dict = {
            "method": "userrecaptcha",
            "googlekey": site_key,
            "pageurl": page_url,
        }

        if invisible:
            params["invisible"] = "1"

        return self._submit_and_wait(**params)

    def solve_recaptcha_v3(
        self,
        site_key: str,
        page_url: str,
        action: str = "",
        min_score: float = 0.3,
    ) -> Optional[str]:
        """解决 reCAPTCHA v3.

        Args:
            site_key: reCAPTCHA 的 site key.
            page_url: 包含验证码的页面 URL.
            action: reCAPTCHA action 参数.
            min_score: 最低分数要求，默认 0.3.

        Returns:
            g-recaptcha-response token，失败返回 None.
        """
        params: dict = {
            "method": "userrecaptcha",
            "version": "v3",
            "googlekey": site_key,
            "pageurl": page_url,
            "min_score": str(min_score),
        }

        if action:
            params["action"] = action

        return self._submit_and_wait(**params)

    def get_balance(self) -> Optional[float]:
        """查询账户余额.

        Returns:
            账户余额（美元），查询失败返回 None.
        """
        try:
            response = self._session.get(
                f"{self.API_URL}/res.php",
                params={
                    "key": self.api_key,
                    "action": "getbalance",
                    "json": "1",
                },
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()
            if result.get("status") == 1:
                return float(result.get("request", 0))

            logger.warning(f"查询余额失败: {result.get('request')}")
            return None

        except Exception as e:
            logger.error(f"查询余额异常: {e}")
            return None

    def report_incorrect(self, captcha_id: str) -> bool:
        """报告验证码识别错误.

        报告错误的识别结果，可获得退款。

        Args:
            captcha_id: 验证码任务 ID.

        Returns:
            报告是否成功.
        """
        try:
            response = self._session.get(
                f"{self.API_URL}/res.php",
                params={
                    "key": self.api_key,
                    "action": "reportbad",
                    "id": captcha_id,
                    "json": "1",
                },
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()
            success = result.get("status") == 1
            if success:
                logger.info(f"已报告错误: {captcha_id}")
            return success

        except Exception as e:
            logger.error(f"报告错误异常: {e}")
            return False

    def _submit_and_wait(self, **params) -> Optional[str]:
        """提交任务并等待结果.

        Args:
            **params: 提交任务的参数.

        Returns:
            识别结果，超时或失败返回 None.
        """
        # 添加 API 密钥和 JSON 格式
        params["key"] = self.api_key
        params["json"] = "1"

        # 提交任务
        try:
            logger.debug(f"提交验证码任务: {params.get('method')}")
            response = self._session.post(
                f"{self.API_URL}/in.php",
                data=params,
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()
            if result.get("status") != 1:
                logger.error(f"提交任务失败: {result.get('request')}")
                return None

            captcha_id = result.get("request")
            logger.info(f"任务已提交，ID: {captcha_id}")

        except Exception as e:
            logger.error(f"提交任务异常: {e}")
            return None

        # 等待结果
        return self._poll_result(captcha_id)

    def _poll_result(self, captcha_id: str) -> Optional[str]:
        """轮询验证码结果.

        Args:
            captcha_id: 验证码任务 ID.

        Returns:
            识别结果，超时或失败返回 None.
        """
        start_time = time.time()
        attempts = 0

        while time.time() - start_time < self.timeout:
            attempts += 1
            time.sleep(self.poll_interval)

            try:
                response = self._session.get(
                    f"{self.API_URL}/res.php",
                    params={
                        "key": self.api_key,
                        "action": "get",
                        "id": captcha_id,
                        "json": "1",
                    },
                    timeout=30,
                )
                response.raise_for_status()

                result = response.json()
                status = result.get("status")
                answer = result.get("request")

                if status == 1:
                    logger.info(f"验证码识别成功: {captcha_id}")
                    return answer

                # 结果未就绪
                if answer == "CAPCHA_NOT_READY":
                    logger.debug(f"结果未就绪，第 {attempts} 次轮询")
                    continue

                # 其他错误
                logger.error(f"查询结果错误: {answer}")
                return None

            except Exception as e:
                logger.error(f"轮询结果异常: {e}")
                continue

        logger.warning(f"等待验证码结果超时: {captcha_id}")
        return None

    def _combine_slider_images(
        self,
        background_base64: str,
        slider_base64: str,
    ) -> str:
        """将滑块和背景图合并为 2Captcha 格式.

        2Captcha 的滑块验证码格式要求将两张图片合并。

        Args:
            background_base64: 背景图 Base64.
            slider_base64: 滑块图 Base64.

        Returns:
            合并后的图片 Base64.
        """
        import io

        from PIL import Image

        # 解码图片
        bg_data = base64.b64decode(background_base64.split(",")[-1])
        slider_data = base64.b64decode(slider_base64.split(",")[-1])

        bg_img = Image.open(io.BytesIO(bg_data))
        slider_img = Image.open(io.BytesIO(slider_data))

        # 创建合并图片（垂直拼接）
        combined_width = max(bg_img.width, slider_img.width)
        combined_height = bg_img.height + slider_img.height

        combined = Image.new("RGB", (combined_width, combined_height), "white")
        combined.paste(bg_img, (0, 0))
        combined.paste(slider_img, (0, bg_img.height))

        # 编码为 Base64
        buffer = io.BytesIO()
        combined.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")


class TwoCaptchaError(Exception):
    """2Captcha 服务异常."""

    ERROR_CODES = {
        "ERROR_WRONG_USER_KEY": "API 密钥格式错误",
        "ERROR_KEY_DOES_NOT_EXIST": "API 密钥不存在",
        "ERROR_ZERO_BALANCE": "账户余额为零",
        "ERROR_PAGEURL": "pageurl 参数缺失或格式错误",
        "ERROR_GOOGLEKEY": "googlekey 参数缺失或格式错误",
        "ERROR_NO_SLOT_AVAILABLE": "无可用工人，请稍后重试",
        "ERROR_MAX_USER_TURN": "请求频率过高",
        "ERROR_BAD_TOKEN_OR_PAGEURL": "reCAPTCHA 令牌或页面 URL 无效",
        "ERROR_TASK_ABSENT": "任务 ID 不存在",
    }

    def __init__(self, error_code: str):
        """初始化异常.

        Args:
            error_code: 2Captcha 错误代码.
        """
        self.error_code = error_code
        self.message = self.ERROR_CODES.get(error_code, f"未知错误: {error_code}")
        super().__init__(self.message)
