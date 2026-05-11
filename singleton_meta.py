import threading
from abc import ABCMeta
from typing import Any, Union


class SingletonMeta(ABCMeta):
    # todo: this masks the type of the class, may have a better solution
    _instances: dict[Any, Any] = {}
    _lock: Union[threading.Lock, threading.RLock] = threading.Lock()  # noqa

    def __call__(cls, *args, **kwargs):
        with cls._lock:
            if cls not in cls._instances:
                instance = super().__call__(*args, **kwargs)
                cls._instances[cls] = instance
        return cls._instances[cls]

    @classmethod
    def reset_instance(mcs, cls):
        """Reset a specific singleton instance for testing purposes."""
        with mcs._lock:
            if cls in mcs._instances:
                del mcs._instances[cls]
