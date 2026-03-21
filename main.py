import utils.net
import utils.clients
import utils.http_session
import utils.transport
import utils.session
import argparse
import multiprocessing
import os
import sys

# 获取资源目录（兼容打包和开发环境）
if getattr(sys, 'frozen', False):
    # 打包后的路径
    base_path = sys._MEIPASS
else:
    # 开发环境路径
    base_path = os.path.dirname(os.path.abspath(__file__))

ASSETS_DIR = os.path.join(base_path, "assets")

# Add vendor directory to import path for vendored dependencies
vendor_dir = os.path.join(base_path, 'vendor')

# 添加防御性检查和友好的错误提示
if os.path.exists(vendor_dir):
    sys.path.insert(0, vendor_dir)
else:
    # vendor 目录不存在时的防御措施
    # 尝试从系统安装的版本导入（开发环境可能需要）
    try:
        import streamget
        print("[WARNING] Using system-installed streamget (vendor directory missing)")
    except ImportError:
        print("[ERROR] streamget module not found - vendor directory is missing!")
        print("[ERROR] Please ensure the application is properly packaged with the vendor directory.")
        print("[ERROR] Reinstall the application or contact technical support.")
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                "关键依赖缺失\n\nvendor/streamget 目录不存在\n程序无法正常运行\n\n请重新下载完整安装包",
                "VoxCap - 依赖错误",
                0x10 | 0x0  # MB_ICONERROR | MB_OK
            )
        sys.exit(1)


import flet as ft
from dotenv import load_dotenv
from screeninfo import get_monitors

from app.app_manager import App, execute_dir
from app.auth.auth_manager import AuthManager
from app.lifecycle.app_close_handler import handle_app_close
from app.lifecycle.tray_manager import TrayManager
from app.ui.components.common.save_progress_overlay import SaveProgressOverlay
from app.ui.layout.responsive_layout import setup_responsive_layout
from app.ui.views.login_view import LoginPage
from app.utils.logger import logger

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 9527
MIN_WIDTH = 800
WINDOW_SCALE = 0.65
MIN_HEIGHT = 700
# ASSETS_DIR 已在文件顶部定义（兼容打包路径）

CONFIG_DIR = os.path.join(base_path if not getattr(sys, 'frozen', False) else os.path.dirname(sys.executable), "config")
LOCALES_DIR = os.path.join(base_path, "locales")


class GlobalState:
    periodic_tasks_started = False


global_state = GlobalState()


def setup_window(page: ft.Page, app: App, is_web: bool) -> None:
    # 使用 execute_dir 获取图标路径（已处理打包和开发环境）
    icon_path = os.path.join(execute_dir, "assets", "icon.ico")
    if os.path.exists(icon_path):
        page.window.icon = icon_path
    else:
        logger.warning(f"Icon not found at: {icon_path}")
    page.window.skip_task_bar = False
    page.window.always_on_top = False
    page.focused = True

    if not is_web:
        try:
            # 使用更合理的窗口尺寸
            monitors = get_monitors()
            if not monitors:
                logger.warning("No monitors detected, using default window size")
                target_width = 1280
                target_height = 800
            else:
                screen = monitors[0]
                target_width = min(int(screen.width * 0.7), 1600)
                target_height = min(int(screen.height * 0.7), 1000)

            # 首先设置标题栏相关属性（这些必须在其他设置之前）
            page.window.frameless = False
            page.window.title_bar_hidden = False
            page.window.title_bar_buttons_hidden = False
            page.window.full_screen = False
            page.window.maximized = False
            page.window.minimizable = True
            page.window.maximizable = True

            # 然后设置尺寸
            page.window.width = target_width
            page.window.height = target_height

            # 立即更新确保设置生效
            page.update()

            logger.info(f"Window setup: {target_width}x{target_height}")
        except Exception as e:
            logger.warning(f"Failed to set window size: {e}")
            # 设置默认尺寸
            page.window.frameless = False
            page.window.title_bar_hidden = False
            page.window.title_bar_buttons_hidden = False
            page.window.full_screen = False
            page.window.width = 1280
            page.window.height = 800
            page.update()


def get_route_handler() -> dict[str, str]:
    return {
        "/": "home",
        "/home": "home",
        "/recordings": "recordings",
        "/transcripts": "transcripts",
        "/downloads": "downloads",
        "/settings": "settings",
        "/storage": "storage",
        "/about": "about",
    }


def handle_route_change(page: ft.Page, app: App) -> callable:
    route_map = get_route_handler()

    def route_change(e: ft.RouteChangeEvent) -> None:
        tr = ft.TemplateRoute(e.route)
        page_name = route_map.get(tr.route)
        if page_name:
            page.run_task(app.switch_page, page_name)
        else:
            logger.warning(f"Unknown route: {e.route}, redirecting to /")
            page.go("/")

    return route_change


def handle_window_event(page: ft.Page, app: App, save_progress_overlay: 'SaveProgressOverlay') -> callable:
    async def on_window_event(e: ft.ControlEvent) -> None:
        if e.data == "close":
            if app.settings.user_config.get("remember_window_size"):
                app.settings.user_config["window_width"] = page.window.width
                app.settings.user_config["window_height"] = page.window.height
                await app.config_manager.save_user_config(app.settings.user_config)
            await handle_app_close(page, app, save_progress_overlay)

    return on_window_event


def handle_disconnect(page: ft.Page, app: App) -> callable:
    """Handle disconnection for web mode."""

    async def disconnect(_: ft.ControlEvent) -> None:
        page.pubsub.unsubscribe_all()
        app.settings.user_config["last_route"] = page.route
        await app.config_manager.save_user_config(app.settings.user_config)
        logger.info(f"Saved last route: {page.route}")

    return disconnect


def handle_page_resize(page: ft.Page, app: App) -> callable:
    """handle page resize"""

    def on_resize(_: ft.ControlEvent) -> None:
        setup_responsive_layout(page, app)
        page.update()

    return on_resize


async def main(page: ft.Page) -> None:
    page.title = "VoxCap"

    # ========== 关键：首先设置标题栏相关属性 ==========
    # 这些必须在所有其他窗口设置之前
    page.window.frameless = False
    page.window.title_bar_hidden = False
    page.window.title_bar_buttons_hidden = False
    page.window.maximizable = True
    page.window.minimizable = True
    page.window.full_screen = False
    page.window.floating = False  # 确保不是浮动窗口

    page.window.min_width = 600  # 增加最小宽度
    page.window.min_height = 500

    # 立即更新确保标题栏设置生效
    page.update()

    is_web = args.web or platform == "web"

    app = App(page)
    page.data = app
    app.is_web_mode = is_web
    app.is_mobile = False
    setup_window(page, app, is_web)

    if not is_web:
        try:
            app.tray_manager = TrayManager(app)
            logger.info("Tray manager initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize tray manager: {e}")

    theme_mode = app.settings.user_config.get("theme_mode", "light")
    if theme_mode == "dark":
        page.theme_mode = ft.ThemeMode.DARK
    else:
        page.theme_mode = ft.ThemeMode.LIGHT

    # 计算目标尺寸 - 使用更合理的大小
    try:
        monitors = get_monitors()
        if not monitors:
            logger.warning("No monitors detected, using default window size")
            target_width = 1280
            target_height = 800
        else:
            screen = monitors[0]
            # 使用屏幕的 70% 而不是 80%，避免窗口过大
            target_width = int(screen.width * 0.7)
            target_height = int(screen.height * 0.7)
            logger.info(f"Screen: {screen.width}x{screen.height}, Window: {target_width}x{target_height}")
        # 限制最大尺寸
        target_width = min(target_width, 1600)
        target_height = min(target_height, 1000)
    except Exception:
        target_width = 1280
        target_height = 800
        logger.info(f"Using default window size: {target_width}x{target_height}")

    save_progress_overlay = SaveProgressOverlay(app)
    page.overlay.append(save_progress_overlay.overlay)

    # 设置窗口尺寸（但不修改标题栏设置）
    page.window.width = target_width
    page.window.height = target_height

    async def load_app():
        if is_web:
            setup_responsive_layout(page, app)
            page.on_resize = handle_page_resize(page, app)
            page.on_disconnect = handle_disconnect(page, app)

        page.add(app.complete_page)
        
        page.on_route_change = handle_route_change(page, app)
        page.window.prevent_close = True
        page.window.on_event = handle_window_event(page, app, save_progress_overlay)
        if is_web:
            global global_state
            if not global_state.periodic_tasks_started:
                global_state.periodic_tasks_started = True
                logger.info("Starting periodic tasks for the first time in web mode")
                page.run_task(app.start_periodic_tasks)
            else:
                logger.info("Periodic tasks already running in web mode, skipping initialization")
        else:
            logger.info("Starting periodic tasks in desktop mode")
            page.run_task(app.start_periodic_tasks)

            if page.platform.value == "windows":
                if hasattr(app, "tray_manager"):
                    try:
                        app.tray_manager.start(page)
                    except Exception as err:
                        logger.error(f"Failed to start tray manager: {err}")

        page.update()

        # 确保窗口居中并显示在最前面
        if not is_web:
            # 在添加内容后，只执行一次居中操作
            page.window.center()
            page.window.to_front()

            # 验证并记录窗口状态
            logger.info(f"=== Window Status Check ===")
            logger.info(f"frameless: {page.window.frameless}")
            logger.info(f"title_bar_hidden: {page.window.title_bar_hidden}")
            logger.info(f"title_bar_buttons_hidden: {page.window.title_bar_buttons_hidden}")
            logger.info(f"full_screen: {page.window.full_screen}")
            logger.info(f"maximized: {page.window.maximized}")
            logger.info(f"width: {page.window.width}")
            logger.info(f"height: {page.window.height}")

            page.update()

        # 始终打开首页
        if page.route != '/home':
            logger.info("Always opening home page")
            page.go("/home")
        else:
            page.go(page.route)

    if is_web:
        auth_manager = AuthManager(app)
        app.auth_manager = auth_manager
        await auth_manager.initialize()
        
        login_required = app.settings.get_config_value("login_required", False)
        
        if login_required:
            session_token = await page.client_storage.get_async("session_token")
            if not session_token or not auth_manager.validate_session(session_token):
                async def on_login_success(token):
                    _session_info = auth_manager.active_sessions.get(token, {})
                    app.current_username = _session_info.get("username")
                    
                    page.clean()
                    await load_app()
                
                page.clean()
                
                login_page = LoginPage(page, auth_manager, on_login_success)
                page.add(login_page.get_view())
                return
            else:
                session_info = auth_manager.active_sessions.get(session_token, {})
                app.current_username = session_info.get("username")
        else:
            app.current_username = "admin"
    
    await load_app()


if __name__ == "__main__":
    # CRITICAL: Must be the very first line to handle multiprocessing in frozen apps
    multiprocessing.freeze_support()

    load_dotenv()
    platform = os.getenv("PLATFORM")
    default_host = os.getenv("HOST", DEFAULT_HOST)
    default_port = int(os.getenv("PORT", DEFAULT_PORT))

    parser = argparse.ArgumentParser(description="Run the Flet app with optional web mode.")
    parser.add_argument("--web", action="store_true", help="Run the app in web mode")
    parser.add_argument("--host", type=str, default=default_host, help=f"Host address (default: {default_host})")
    parser.add_argument("--port", type=int, default=9527, help="Web server port")
    # Use parse_known_args to avoid crashing on internal multiprocessing arguments if freeze_support fails (double safety)
    args, unknown = parser.parse_known_args()

    if args.web or platform == "web":
        # Web mode
        logger.info(f"Starting in web mode on port {args.port}...")
        ft.app(
            target=main,
            view=ft.AppView.WEB_BROWSER,
            host=args.host,
            port=args.port,
            assets_dir=ASSETS_DIR,
            use_color_emoji=True,
            web_renderer=ft.WebRenderer.CANVAS_KIT
        )

    else:
        ft.app(target=main, assets_dir=ASSETS_DIR)
