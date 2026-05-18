"""OpenCV 滑块验证码识别模块.

基于 OpenCV 模板匹配算法实现滑块验证码的自动识别，
并提供人类-like 的滑动轨迹生成。
"""

import base64
import random
from io import BytesIO
from typing import Optional

import cv2
import numpy as np
from PIL import Image


class LocalSliderSolver:
    """本地滑块验证码识别器（基于 OpenCV）.

    使用模板匹配算法识别滑块在背景图中的位置，
    并生成模拟人类操作的滑动轨迹。

    Attributes:
        debug: 是否启用调试模式，启用后会保存中间处理图片.
        confidence_threshold: 匹配置信度阈值，低于此值认为识别失败.
    """

    def __init__(self, debug: bool = False, confidence_threshold: float = 0.5):
        """初始化滑块识别器.

        Args:
            debug: 是否启用调试模式，默认 False.
            confidence_threshold: 匹配置信度阈值，默认 0.5.
        """
        self.debug = debug
        self.confidence_threshold = confidence_threshold

    def solve(
        self,
        background_base64: str,
        slider_base64: str,
    ) -> Optional[int]:
        """识别滑块需要移动的距离.

        使用 OpenCV 的模板匹配算法，在背景图中查找滑块模板的位置。

        Args:
            background_base64: 背景图的 Base64 编码字符串.
            slider_base64: 滑块图的 Base64 编码字符串.

        Returns:
            滑块需要移动的水平距离（像素），识别失败返回 None.

        Example:
            >>> solver = LocalSliderSolver()
            >>> distance = solver.solve(bg_base64, slider_base64)
            >>> if distance:
            ...     print(f"需要滑动 {distance} 像素")
        """
        # 解码图片
        bg_img = self._base64_to_cv2(background_base64)
        slider_img = self._base64_to_cv2(slider_base64)

        if bg_img is None or slider_img is None:
            return None

        # 转换为灰度图进行匹配
        bg_gray = cv2.cvtColor(bg_img, cv2.COLOR_BGR2GRAY)
        slider_gray = cv2.cvtColor(slider_img, cv2.COLOR_BGR2GRAY)

        # 使用归一化相关系数匹配方法
        result = cv2.matchTemplate(bg_gray, slider_gray, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

        if self.debug:
            # 绘制匹配结果用于调试
            debug_img = bg_img.copy()
            h, w = slider_gray.shape[:2]
            cv2.rectangle(
                debug_img,
                max_loc,
                (max_loc[0] + w, max_loc[1] + h),
                (0, 255, 0),
                2,
            )
            cv2.imwrite("debug_slider_match.png", debug_img)

        # 检查置信度
        if max_val < self.confidence_threshold:
            return None

        # 返回水平移动距离
        return max_loc[0]

    def solve_from_images(
        self,
        background_image: Image.Image,
        slider_image: Image.Image,
    ) -> Optional[int]:
        """直接从 PIL Image 对象识别滑块位置.

        Args:
            background_image: 背景图 PIL Image 对象.
            slider_image: 滑块图 PIL Image 对象.

        Returns:
            滑块需要移动的水平距离（像素），识别失败返回 None.
        """
        bg_base64 = self._pil_to_base64(background_image)
        slider_base64 = self._pil_to_base64(slider_image)
        return self.solve(bg_base64, slider_base64)

    def generate_trajectory(self, distance: int) -> list[int]:
        """生成人类-like 滑动轨迹.

        使用改进的物理模型模拟人类滑动行为：
        - 加速阶段：初始加速，模拟启动动作
        - 匀速阶段：保持稳定速度
        - 减速阶段：接近目标时减速
        - 微抖动：添加随机噪声模拟人类不稳定

        Args:
            distance: 需要滑动的总距离（像素）.

        Returns:
            每步移动距离的列表，总和等于目标距离.

        Example:
            >>> solver = LocalSliderSolver()
            >>> trajectory = solver.generate_trajectory(100)
            >>> print(f"总共 {len(trajectory)} 步")
        """
        trajectory: list[int] = []
        current = 0

        # 物理参数
        velocity = 0.0  # 当前速度
        time_step = 0.2  # 时间间隔（秒）

        while current < distance:
            remaining = distance - current

            # 根据剩余距离动态调整加速度
            if remaining > distance * 0.6:
                # 加速阶段
                acceleration = random.uniform(2.0, 3.0)
            elif remaining > distance * 0.2:
                # 匀速阶段
                acceleration = random.uniform(-0.5, 0.5)
            else:
                # 减速阶段
                acceleration = random.uniform(-3.0, -2.0)

            # 添加随机噪声模拟人类不稳定
            acceleration += random.uniform(-0.5, 0.5)

            # 更新速度（确保非负）
            velocity = max(0.0, velocity + acceleration * time_step)

            # 计算位移
            move = velocity * time_step + 0.5 * acceleration * time_step * time_step
            move = max(0.0, move)  # 确保正向移动

            # 添加微抖动
            jitter = random.uniform(-1.0, 1.0)

            step = int(round(move + jitter))
            step = max(1, step)  # 至少移动 1 像素

            current += step
            trajectory.append(step)

            # 防止无限循环
            if len(trajectory) > 1000:
                break

        # 校准最终位置
        total = sum(trajectory)
        if total != distance:
            diff = distance - total
            trajectory.append(diff)

        return trajectory

    def generate_trajectory_with_time(
        self,
        distance: int,
        duration: float = 1.0,
    ) -> list[tuple[int, float]]:
        """生成带时间戳的滑动轨迹.

        Args:
            distance: 需要滑动的总距离（像素）.
            duration: 期望的总耗时（秒），默认 1.0 秒.

        Returns:
            列表，每个元素为 (移动距离, 时间偏移) 的元组.
        """
        trajectory = self.generate_trajectory(distance)
        total_steps = len(trajectory)

        result: list[tuple[int, float]] = []
        elapsed = 0.0

        for i, step in enumerate(trajectory):
            # 非均匀时间分布，开始和结束较慢
            progress = i / total_steps if total_steps > 0 else 0
            time_factor = 1.0 + 0.5 * (1.0 - abs(progress - 0.5) * 2)
            step_time = (duration / total_steps) * time_factor

            result.append((step, elapsed))
            elapsed += step_time

        return result

    def _base64_to_cv2(self, base64_str: str) -> Optional[np.ndarray]:
        """将 Base64 字符串转换为 OpenCV 图片.

        Args:
            base64_str: Base64 编码的图片字符串.

        Returns:
            OpenCV 格式的图片数组，转换失败返回 None.
        """
        try:
            # 处理可能包含 data:image 前缀的情况
            if "," in base64_str:
                base64_str = base64_str.split(",")[1]

            img_data = base64.b64decode(base64_str)
            nparr = np.frombuffer(img_data, np.uint8)
            return cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        except Exception:
            return None

    def _pil_to_base64(self, image: Image.Image) -> str:
        """将 PIL Image 转换为 Base64 字符串.

        Args:
            image: PIL Image 对象.

        Returns:
            Base64 编码的图片字符串.
        """
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    def preprocess_slider(self, slider_img: np.ndarray) -> np.ndarray:
        """预处理滑块图片，去除透明背景等干扰.

        Args:
            slider_img: 原始滑块图片.

        Returns:
            预处理后的滑块图片.
        """
        # 如果图片有 alpha 通道，转换为白色背景
        if slider_img.shape[-1] == 4:
            # 分离通道
            b, g, r, a = cv2.split(slider_img)
            # 创建白色背景
            white_bg = np.ones_like(b) * 255
            # alpha 混合
            alpha = a / 255.0
            b = (b * alpha + white_bg * (1 - alpha)).astype(np.uint8)
            g = (g * alpha + white_bg * (1 - alpha)).astype(np.uint8)
            r = (r * alpha + white_bg * (1 - alpha)).astype(np.uint8)
            slider_img = cv2.merge([b, g, r])

        return slider_img


class SliderSolverError(Exception):
    """滑块验证码识别异常."""

    pass
