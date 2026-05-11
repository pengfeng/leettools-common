import threading

from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi

from leettools.common.settings import CommonSettings
from leettools.common.singleton_meta import SingletonMeta


class SingletonMetaMongo(SingletonMeta):
    _lock: threading.Lock = threading.Lock()


class MongoDBClient(metaclass=SingletonMetaMongo):
    def __init__(self, settings: CommonSettings):
        if not hasattr(self, "initialized"):  # This ensures __init__ is only called once
            self.initialized = True
            self.mongo_client = MongoClient(
                settings.MONGO_URI,
                server_api=ServerApi("1"),
                maxPoolSize=100,
                minPoolSize=10,
            )

    def get_client(self) -> MongoClient:
        return self.mongo_client
