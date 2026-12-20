"""Nachgestelltes torch für den CI-Lauf „wie auf dem KI-Rechner“.

Nur über PYTHONPATH eingebunden (siehe .github/workflows/ki-sehen.yml), nie
von den Tests selbst. Es verhält sich in zwei Punkten wie torch 2.13 mit CUDA
auf dem KI-Rechner (Befund vom 20.12.2026):

- Eine Grafikkarte ist da.
- Ein zweites Laden im selben Prozess endet mit SystemError.
"""
import builtins
import types

if getattr(builtins, '_ki_sehen_torch_geladen', False):
    raise SystemError('nachgestellt: torch lässt sich in einem Prozess nur einmal laden')
builtins._ki_sehen_torch_geladen = True

cuda = types.SimpleNamespace(
    is_available=lambda: True,
    get_device_name=lambda nummer: 'RTX 3090 (nachgestellt)',
    empty_cache=lambda: None,
    reset_peak_memory_stats=lambda: None,
    max_memory_reserved=lambda: 0,
    synchronize=lambda: None,
)
