"""Requested versus actually registered bindings, with transactional live edits."""
from dataclasses import dataclass
from core.bindings import parse_binding


@dataclass(frozen=True)
class BindingApplyResult:
    requested: dict
    active: dict
    failures: dict
    applied: bool
    message: str = ''


class InputService:
    def __init__(self, registry):
        self.registry = registry
        self._texts = {}
        self.last_result = None

    def apply(self, bindings):
        requested = dict(bindings)
        previous = dict(self._texts)
        message = ''
        try:
            self.registry.replace(requested)
        except RuntimeError as exc:
            message = str(exc)
        # Recovered registrations may correspond to the old dictionary.
        texts = previous if message and previous else requested
        active = {}
        registered_actions = set(self.registry.actions.values())
        for action, text in texts.items():
            parsed = self.registry.bindings.get(action)
            active[action] = text if parsed and (parsed.mouse_flag or action in registered_actions) else ''
        failures = {action: message for action, text in requested.items()
                    if parse_binding(text) != parse_binding(active.get(action, ''))}
        applied = not message and not failures
        self._texts = texts
        result = BindingApplyResult(requested, active, failures, applied, message)
        self.last_result = result
        return result
