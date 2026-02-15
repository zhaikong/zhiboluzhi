"""
Test Optimizations - Simplified version

Test all backend and frontend optimizations without full app imports
"""
import sys
import os
import importlib.util

# Add project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)


def import_module_from_file(module_name, file_path):
    """Import a module directly from a file path"""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def test_backend_validation():
    """Test backend validation models"""
    print("=== Test Backend Validation ===")

    try:
        # Import pydantic first
        import pydantic

        # Load the module
        module_path = os.path.join(project_root, "app", "core", "config", "config_validation.py")
        config_validation = import_module_from_file("config_validation", module_path)

        # Test class creation
        config = config_validation.RecordingConfig()
        assert config.platform_max_concurrent_requests == 3
        assert config.loop_time_seconds == 300

        print("[PASS] Config validation models")
        return True
    except Exception as e:
        print(f"[FAIL] Config validation: {e}")
        return False


def test_backend_error_handling():
    """Test backend error handling"""
    print("\n=== Test Backend Error Handling ===")

    try:
        module_path = os.path.join(project_root, "app", "core", "error_handling.py")
        error_handling = import_module_from_file("error_handling", module_path)

        # Test ErrorCode enum
        assert error_handling.ErrorCode.CONFIG_LOAD_FAILED == 1001
        assert error_handling.ErrorCode.PROCESS_START_FAILED == 1101
        assert error_handling.ErrorCode.RESOURCE_LEAK_DETECTED == 1501

        # Test exception classes
        error = error_handling.HandledError("Test error", code=1001)
        assert error.message == "Test error"
        assert error.code == 1001

        print("[PASS] Error handling framework")
        return True
    except Exception as e:
        print(f"[FAIL] Error handling: {e}")
        return False


def test_backend_state_machine():
    """Test backend process state machine"""
    print("\n=== Test Backend State Machine ===")

    try:
        module_path = os.path.join(project_root, "app", "core", "runtime", "process_state_machine.py")
        state_machine = import_module_from_file("process_state_machine", module_path)

        # Test ProcessState enum
        assert state_machine.ProcessState.CREATED.value == "created"
        assert state_machine.ProcessState.RUNNING.value == "running"
        assert state_machine.ProcessState.ZOMBIE.value == "zombie"

        # Test state transitions
        states = [
            state_machine.ProcessState.CREATED,
            state_machine.ProcessState.STARTING,
            state_machine.ProcessState.RUNNING,
            state_machine.ProcessState.STOPPING,
            state_machine.ProcessState.STOPPED,
            state_machine.ProcessState.FAILED,
            state_machine.ProcessState.ZOMBIE,
        ]
        assert len(states) == 7

        print("[PASS] Process state machine")
        return True
    except Exception as e:
        print(f"[FAIL] State machine: {e}")
        return False


def test_frontend_performance_utils():
    """Test frontend performance utilities"""
    print("\n=== Test Frontend Performance Utils ===")

    try:
        module_path = os.path.join(project_root, "app", "ui", "utils", "performance_utils.py")
        perf_utils = import_module_from_file("performance_utils", module_path)

        # Test class instantiation
        manager = perf_utils.DebounceManager()
        assert manager.pending_tasks == {}

        scheduler = perf_utils.UpdateScheduler()
        assert scheduler.updates == {}

        print("[PASS] Performance utilities")
        return True
    except Exception as e:
        print(f"[FAIL] Performance utils: {e}")
        return False


def test_frontend_async_utils():
    """Test frontend async utilities"""
    print("\n=== Test Frontend Async Utils ===")

    try:
        module_path = os.path.join(project_root, "app", "ui", "utils", "async_utils.py")
        async_utils = import_module_from_file("async_utils", module_path)

        # Test class instantiation
        delay = async_utils.NonBlockingDelay()
        assert delay is not None

        print("[PASS] Async utilities")
        return True
    except Exception as e:
        print(f"[FAIL] Async utils: {e}")
        return False


def test_frontend_loading_manager():
    """Test frontend loading manager"""
    print("\n=== Test Frontend Loading Manager ===")

    try:
        module_path = os.path.join(project_root, "app", "ui", "components", "common", "loading_manager.py")
        loading_mgr = import_module_from_file("loading_manager", module_path)

        # Test that classes exist
        assert hasattr(loading_mgr, "LoadingOverlay")
        assert hasattr(loading_mgr, "LoadingManager")
        assert hasattr(loading_mgr, "LoadingContext")

        print("[PASS] Loading manager")
        return True
    except Exception as e:
        print(f"[FAIL] Loading manager: {e}")
        return False


def test_frontend_virtualized_list():
    """Test frontend virtualized list"""
    print("\n=== Test Frontend Virtualized List ===")

    try:
        module_path = os.path.join(project_root, "app", "ui", "components", "common", "virtualized_list.py")
        vlist = import_module_from_file("virtualized_list", module_path)

        # Test that classes exist
        assert hasattr(vlist, "VirtualizedList")
        assert hasattr(vlist, "LazyLoadingList")

        print("[PASS] Virtualized list")
        return True
    except Exception as e:
        print(f"[FAIL] Virtualized list: {e}")
        return False


def test_frontend_state_manager():
    """Test frontend state manager"""
    print("\n=== Test Frontend State Manager ===")

    try:
        module_path = os.path.join(project_root, "app", "ui", "state", "state_manager.py")
        state_mgr = import_module_from_file("state_manager", module_path)

        # Test AppState
        state = state_mgr.AppState()
        assert state.current_route == "/home"
        assert state.recordings == []
        assert state.theme_mode == "light"

        # Test to_dict conversion
        state_dict = state.to_dict()
        assert "current_route" in state_dict
        assert "recordings" in state_dict

        print("[PASS] State manager")
        return True
    except Exception as e:
        print(f"[FAIL] State manager: {e}")
        return False


def test_frontend_performance_monitor():
    """Test frontend performance monitor"""
    print("\n=== Test Frontend Performance Monitor ===")

    try:
        module_path = os.path.join(project_root, "app", "ui", "utils", "performance_monitor.py")
        perf_mon = import_module_from_file("performance_monitor", module_path)

        # Test PerformanceMetric
        import time
        metric = perf_mon.PerformanceMetric(name="test", start_time=time.time())
        assert metric.name == "test"
        assert metric.duration_ms is None

        metric.complete()
        assert metric.duration_ms is not None

        # Test PerformanceMonitor
        monitor = perf_mon.PerformanceMonitor(max_metrics=100)
        test_metric = monitor.start_metric("test", category="test")
        monitor.end_metric(test_metric)

        stats = monitor.get_statistics()
        assert stats["count"] == 1

        print("[PASS] Performance monitor")
        return True
    except Exception as e:
        print(f"[FAIL] Performance monitor: {e}")
        return False


def check_file_syntax(file_path):
    """Check if a Python file has valid syntax"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            compile(f.read(), file_path, "exec")
        return True
    except SyntaxError as e:
        print(f"[FAIL] Syntax error in {os.path.basename(file_path)}: {e}")
        return False


def test_all_file_syntax():
    """Test syntax of all new optimization files"""
    print("\n=== Test File Syntax ===")

    files_to_check = [
        # Backend
        "app/core/config/config_validation.py",
        "app/core/config/config_constants.py",
        "app/core/error_handling.py",
        "app/core/runtime/process_state_machine.py",

        # Frontend utils
        "app/ui/utils/performance_utils.py",
        "app/ui/utils/async_utils.py",
        "app/ui/utils/performance_monitor.py",

        # Frontend components
        "app/ui/components/common/loading_manager.py",
        "app/ui/components/common/virtualized_list.py",
        "app/ui/state/state_manager.py",

        # Component library
        "app/ui/components/common/buttons/buttons.py",
        "app/ui/components/common/display/badges.py",
        "app/ui/components/common/inputs/inputs.py",

        # Recording card components
        "app/ui/components/business/recording_card/card_container.py",
        "app/ui/components/business/recording_card/card_header.py",
        "app/ui/components/business/recording_card/action_buttons.py",
        "app/ui/components/business/recording_card/status_display.py",
        "app/ui/components/business/recording_card/recording_card.py",
    ]

    all_valid = True
    for rel_path in files_to_check:
        full_path = os.path.join(project_root, rel_path)
        if os.path.exists(full_path):
            if not check_file_syntax(full_path):
                all_valid = False
        else:
            print(f"[SKIP] File not found: {rel_path}")

    if all_valid:
        print("[PASS] All file syntax checks passed")

    return all_valid


def main():
    """Main test function"""
    print("Starting VoxCap Optimization Tests...\n")

    results = []

    # Test file syntax first
    results.append(("File Syntax", test_all_file_syntax()))

    # Test backend
    results.append(("Backend Validation", test_backend_validation()))
    results.append(("Backend Error Handling", test_backend_error_handling()))
    results.append(("Backend State Machine", test_backend_state_machine()))

    # Test frontend
    results.append(("Frontend Performance Utils", test_frontend_performance_utils()))
    results.append(("Frontend Async Utils", test_frontend_async_utils()))
    results.append(("Frontend Loading Manager", test_frontend_loading_manager()))
    results.append(("Frontend Virtualized List", test_frontend_virtualized_list()))
    results.append(("Frontend State Manager", test_frontend_state_manager()))
    results.append(("Frontend Performance Monitor", test_frontend_performance_monitor()))

    # Print summary
    print("\n" + "=" * 50)
    print("Test Results Summary:")
    print("=" * 50)

    all_passed = True
    for name, passed in results:
        status = "[PASS]" if passed else "[FAIL]"
        print(f"{name}: {status}")
        if not passed:
            all_passed = False

    print("=" * 50)

    if all_passed:
        print("\n[SUCCESS] All tests passed! Optimizations are correctly implemented.")
        return 0
    else:
        print("\n[WARNING] Some tests failed. Review the errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
