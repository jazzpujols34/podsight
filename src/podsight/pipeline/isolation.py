"""The one place a pipeline step may catch every exception.

Steps process many episodes, call provider SDKs that raise unrelated error
types, and must not let one bad episode stop the others. Wrap the per-episode
work in `attempt` and turn the collected failures into a non-zero exit code.
Catching `Exception` anywhere else is a lint error.
"""
from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import ParamSpec, TypeVar

T = TypeVar("T")
P = ParamSpec("P")


@dataclass(frozen=True)
class Failure:
    label: str
    error: Exception

    def __str__(self) -> str:
        return f"{self.label}: {self.error}"


def attempt(label: str, work: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T | Failure:
    """Run `work(*args, **kwargs)`; on any exception return a Failure instead."""
    try:
        return work(*args, **kwargs)
    except Exception as e:
        return Failure(label, e)


def report(failure: Failure, prefix: str = "FAILED") -> None:
    print(f"  {prefix} {failure}", file=sys.stderr, flush=True)
