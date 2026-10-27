"""Global pytest configuration and fixtures for AegisQuery test suite."""

import os

# Prevent OpenBLAS / OMP thread pool exhaustion on Windows multi-core CPUs
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

# Ensure tests use mock LLM provider by default to run offline and deterministically
os.environ["LLM_PROVIDER"] = "mock"
