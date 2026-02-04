"""Tests for Safe module imports and exports.

These tests verify that all classes, types, and errors are properly
exported from the safe subpackage and main package.
"""

import pytest


class TestSafeSubpackageImports:
    """Tests for imports from lume_market_maker.safe."""

    def test_import_safe_executor(self):
        """Test SafeExecutor can be imported."""
        from lume_market_maker.safe import SafeExecutor
        assert SafeExecutor is not None

    def test_import_safe_wallet_manager(self):
        """Test SafeWalletManager can be imported."""
        from lume_market_maker.safe import SafeWalletManager
        assert SafeWalletManager is not None

    def test_import_types(self):
        """Test all type classes can be imported."""
        from lume_market_maker.safe import (
            Operation,
            PositionBalances,
            SafeCall,
            SafeTransactionResult,
        )
        assert Operation is not None
        assert PositionBalances is not None
        assert SafeCall is not None
        assert SafeTransactionResult is not None

    def test_import_errors(self):
        """Test all error classes can be imported."""
        from lume_market_maker.safe import (
            InsufficientAllowanceError,
            InsufficientBalanceError,
            MarketNotResolvedError,
            SafeError,
            SafeExecutionError,
            SafeNotDeployedError,
            SafeWalletError,
        )
        assert SafeError is not None
        assert SafeWalletError is not None
        assert SafeExecutionError is not None
        assert InsufficientBalanceError is not None
        assert InsufficientAllowanceError is not None
        assert MarketNotResolvedError is not None
        assert SafeNotDeployedError is not None


class TestMainPackageImports:
    """Tests for imports from lume_market_maker main package."""

    def test_import_safe_executor_from_main(self):
        """Test SafeExecutor can be imported from main package."""
        from lume_market_maker import SafeExecutor
        assert SafeExecutor is not None

    def test_import_safe_wallet_manager_from_main(self):
        """Test SafeWalletManager can be imported from main package."""
        from lume_market_maker import SafeWalletManager
        assert SafeWalletManager is not None

    def test_import_types_from_main(self):
        """Test all type classes can be imported from main package."""
        from lume_market_maker import (
            Operation,
            PositionBalances,
            SafeCall,
            SafeTransactionResult,
        )
        assert Operation is not None
        assert PositionBalances is not None
        assert SafeCall is not None
        assert SafeTransactionResult is not None

    def test_import_errors_from_main(self):
        """Test all error classes can be imported from main package."""
        from lume_market_maker import (
            InsufficientAllowanceError,
            InsufficientBalanceError,
            MarketNotResolvedError,
            SafeError,
            SafeExecutionError,
            SafeNotDeployedError,
            SafeWalletError,
        )
        assert SafeError is not None
        assert SafeWalletError is not None
        assert SafeExecutionError is not None
        assert InsufficientBalanceError is not None
        assert InsufficientAllowanceError is not None
        assert MarketNotResolvedError is not None
        assert SafeNotDeployedError is not None

    def test_import_safe_constants_from_main(self):
        """Test Safe-related constants can be imported from main package."""
        from lume_market_maker import (
            CTF_ADDRESS,
            SAFE_MULTISEND,
            SAFE_PROXY_FACTORY,
            SAFE_SINGLETON,
            USDC_ADDRESS,
        )
        assert CTF_ADDRESS is not None
        assert USDC_ADDRESS is not None
        assert SAFE_PROXY_FACTORY is not None
        assert SAFE_MULTISEND is not None
        assert SAFE_SINGLETON is not None


class TestAllExports:
    """Tests for __all__ exports."""

    def test_safe_subpackage_all(self):
        """Test safe subpackage __all__ contains expected exports."""
        from lume_market_maker import safe

        expected_exports = [
            "SafeExecutor",
            "SafeWalletManager",
            "Operation",
            "PositionBalances",
            "SafeCall",
            "SafeTransactionResult",
            "SafeError",
            "SafeWalletError",
            "SafeExecutionError",
            "InsufficientBalanceError",
            "InsufficientAllowanceError",
            "MarketNotResolvedError",
            "SafeNotDeployedError",
        ]

        for export in expected_exports:
            assert export in safe.__all__, f"{export} should be in safe.__all__"

    def test_main_package_all_contains_safe_exports(self):
        """Test main package __all__ contains Safe exports."""
        import lume_market_maker

        safe_exports = [
            "SafeExecutor",
            "SafeWalletManager",
            "Operation",
            "PositionBalances",
            "SafeCall",
            "SafeTransactionResult",
            "SafeError",
            "SafeWalletError",
            "SafeExecutionError",
            "InsufficientBalanceError",
            "InsufficientAllowanceError",
            "MarketNotResolvedError",
            "SafeNotDeployedError",
            "CTF_ADDRESS",
            "USDC_ADDRESS",
            "SAFE_PROXY_FACTORY",
            "SAFE_MULTISEND",
            "SAFE_SINGLETON",
        ]

        for export in safe_exports:
            assert export in lume_market_maker.__all__, (
                f"{export} should be in lume_market_maker.__all__"
            )


class TestImportedClassesAreCorrect:
    """Tests that imported classes are the correct types."""

    def test_operation_is_int_enum(self):
        """Test Operation is an IntEnum."""
        from enum import IntEnum

        from lume_market_maker.safe import Operation

        assert issubclass(Operation, IntEnum)

    def test_safe_call_is_dataclass(self):
        """Test SafeCall is a dataclass."""
        from dataclasses import fields

        from lume_market_maker.safe import SafeCall

        # dataclasses have __dataclass_fields__
        assert hasattr(SafeCall, "__dataclass_fields__")
        field_names = [f.name for f in fields(SafeCall)]
        assert "target" in field_names
        assert "value" in field_names
        assert "data" in field_names
        assert "operation" in field_names

    def test_errors_are_exceptions(self):
        """Test all error classes are exceptions."""
        from lume_market_maker.safe import (
            InsufficientAllowanceError,
            InsufficientBalanceError,
            MarketNotResolvedError,
            SafeError,
            SafeExecutionError,
            SafeNotDeployedError,
            SafeWalletError,
        )

        error_classes = [
            SafeError,
            SafeWalletError,
            SafeExecutionError,
            InsufficientBalanceError,
            InsufficientAllowanceError,
            MarketNotResolvedError,
            SafeNotDeployedError,
        ]

        for cls in error_classes:
            assert issubclass(cls, Exception), f"{cls.__name__} should be an Exception"
