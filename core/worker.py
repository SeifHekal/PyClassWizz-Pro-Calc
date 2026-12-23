"""Subprocess worker with timeout and cancellation for heavy symbolic/logic computations."""

from __future__ import annotations

import multiprocessing
import queue as queue_mod
import threading
import time
from typing import Any

from core.math_engine import (
    AngleUnit,
    CalcSettings,
    ImagUnit,
    MathEngine,
    MathResult,
    NumberFormat,
)


def serialize_engine_state(engine: MathEngine) -> dict[str, Any]:
    """Snapshot MathEngine settings, variables, and ans into a picklable dict."""
    s = engine.settings
    return {
        "settings": {
            "angle_unit": s.angle_unit.value,
            "imag_unit": s.imag_unit.value,
            "number_format": s.number_format.value,
            "precision": s.precision,
            "si_prefixes_enabled": s.si_prefixes_enabled,
        },
        "variables": dict(engine.variables),
        "ans": engine.ans,
    }


def _build_engine_from_state(state: dict[str, Any] | None) -> MathEngine:
    if not state:
        return MathEngine()
    s_data = state.get("settings", {})
    settings = CalcSettings(
        angle_unit=AngleUnit(s_data.get("angle_unit", AngleUnit.DEG.value)),
        imag_unit=ImagUnit(s_data.get("imag_unit", ImagUnit.I.value)),
        number_format=NumberFormat(s_data.get("number_format", NumberFormat.NORM1.value)),
        precision=int(s_data.get("precision", 4)),
        si_prefixes_enabled=bool(s_data.get("si_prefixes_enabled", True)),
    )
    engine = MathEngine(settings)
    if "variables" in state and isinstance(state["variables"], dict):
        engine.variables.update(state["variables"])
    if "ans" in state:
        engine.ans = state["ans"]
    return engine


def _worker_entry(fn_name: str, payload: dict[str, Any], out_queue: Any) -> None:
    """Top-level spawnable worker entry point."""
    try:
        if fn_name == "_sleep_test":
            time.sleep(float(payload.get("seconds", 2.0)))
            out_queue.put({"result": MathResult(ok=True, decimal_str="done")})
            return

        engine = _build_engine_from_state(payload.get("state"))
        if fn_name == "evaluate":
            res = engine.evaluate(payload["raw_input"], record_history=False)
        elif fn_name == "solve_equation":
            res = engine.solve_equation(
                payload["eq_str"],
                var_name=payload.get("var_name", "x"),
                initial_guess=float(payload.get("initial_guess", 0.0)),
            )
        elif fn_name == "integrate":
            res = engine.integrate(
                payload["expr_str"],
                var_name=payload.get("var_name", "x"),
                lower=payload.get("lower"),
                upper=payload.get("upper"),
            )
        elif fn_name == "differentiate":
            res = engine.differentiate(
                payload["expr_str"],
                var_name=payload.get("var_name", "x"),
                eval_at=payload.get("eval_at"),
            )
        elif fn_name == "boolean_analyze":
            from core.cs_engine import BooleanLogicEngine

            res = BooleanLogicEngine.analyze(payload["expr_str"])
            out_queue.put({"result": res})
            return
        else:
            res = MathResult(ok=False, error_type="Worker Error", error_message=f"Unknown task '{fn_name}'.")

        out_queue.put({
            "result": res,
            "ans": engine.ans,
            "variables": engine.variables,
        })
    except Exception as exc:
        out_queue.put({
            "result": MathResult(ok=False, error_type="Math Error", error_message=str(exc)),
        })


def _terminate_process(proc: multiprocessing.Process) -> None:
    if proc.is_alive():
        proc.terminate()
        proc.join(timeout=1.0)
    if proc.is_alive():
        proc.kill()
        proc.join(timeout=0.5)


def run_with_timeout(
    fn_name: str,
    payload: dict[str, Any],
    timeout_s: float = 5.0,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Run a heavy engine operation in an isolated spawn subprocess with timeout & cancel."""
    ctx = multiprocessing.get_context("spawn")
    out_queue: Any = ctx.Queue(maxsize=1)
    proc = ctx.Process(target=_worker_entry, args=(fn_name, payload, out_queue), daemon=True)
    proc.start()

    deadline = time.monotonic() + timeout_s
    data: dict[str, Any] | None = None
    try:
        while time.monotonic() < deadline:
            if cancel_event is not None and cancel_event.is_set():
                _terminate_process(proc)
                return {
                    "result": MathResult(
                        ok=False,
                        error_type="Cancelled",
                        error_message="Computation cancelled by user.",
                    ),
                    "cancelled": True,
                }
            try:
                data = out_queue.get(timeout=0.05)
                break
            except queue_mod.Empty:
                if not proc.is_alive():
                    try:
                        data = out_queue.get_nowait()
                    except queue_mod.Empty:
                        pass
                    break

        if data is None:
            _terminate_process(proc)
            return {
                "result": MathResult(
                    ok=False,
                    error_type="Time Out Error",
                    error_message=f"Computation timed out after {timeout_s:g}s.",
                ),
                "timed_out": True,
            }

        proc.join(timeout=0.5)
        return data
    finally:
        if proc.is_alive():
            _terminate_process(proc)
        out_queue.close()
        out_queue.join_thread()
