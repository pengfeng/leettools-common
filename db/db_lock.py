from abc import ABC, abstractmethod

from leettools.common.settings import CommonSettings


class DBLock(ABC):
    @abstractmethod
    def acquire(self, lock_name: str, expire_time=10):
        """
        Acquires a lock on the given lock name.

        Args:
            lock_name: The name of the lock to acquire.
            expire_time: The time in seconds for the lock to expire.

        Returns:
            True if the lock was acquired, False otherwise.
        """
        pass

    @abstractmethod
    def release(self, lock_name: str):
        """
        Releases a lock on the given lock name.

        Args:
            lock_name: The name of the lock to release.
        """
        pass


def get_db_lock(settings: CommonSettings) -> DBLock:
    """
    Factory function to create the appropriate DBLock implementation based on DOC_STORE_TYPE.

    Args:
        settings: The system settings containing DOC_STORE_TYPE configuration.

    Returns:
        An instance of DBLock implementation (MongoDBLock, DuckDBLock, etc.).
    """
    from leettools.common.utils import factory_util

    return factory_util.create_manager_with_repo_type(
        manager_name="db_lock",
        repo_type=settings.DOC_STORE_TYPE,
        base_class=DBLock,
        settings=settings,
    )
