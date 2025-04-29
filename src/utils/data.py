import polars as pl

#########
# types #
#########

"""
Utility module for data type operations.

This module provides type definitions and utilities for handling data types
in the water quality analysis package.
"""

NumericType = [
    # List of polars numeric data types for type filtering
    pl.Decimal,
    pl.Float32,
    pl.Float64,
    pl.Int8,
    pl.Int16,
    pl.Int32,
    pl.Int64,
    pl.Int128,
    pl.UInt8,
    pl.UInt16,
    pl.UInt32,
    pl.UInt64,
]
