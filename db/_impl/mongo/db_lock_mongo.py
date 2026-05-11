import time
from datetime import timedelta

from pymongo import ReturnDocument, errors

from leettools.common.db.db_lock import DBLock
from leettools.common.db.mongo.mongo_db_client import MongoDBClient
from leettools.common.settings import CommonSettings
from leettools.common.utils import time_utils


class MongoDBLock(DBLock):
    def __init__(self, settings: CommonSettings) -> None:
        self.settings = settings
        self.mongoclient = MongoDBClient(settings).get_client()
        self.mongo_db_name = settings.DB_CORE
        self.collection_name = settings.COLLECTION_LOCKS
        self.db_common = self.mongoclient[self.mongo_db_name]
        self.collection_locks = self.db_common[self.collection_name]

    def acquire(self, lock_name: str, expire_time=10):
        expire_at = time_utils.current_datetime() + timedelta(seconds=expire_time)
        while True:
            try:
                result = self.collection_locks.find_one_and_update(
                    {
                        "_id": lock_name,
                        "expire_at": {"$lt": time_utils.current_datetime()},
                    },
                    {"$set": {"expire_at": expire_at}},
                    upsert=True,
                    return_document=ReturnDocument.AFTER,
                )
                if result:
                    return True
            except errors.DuplicateKeyError:
                pass  # Ignore duplicate key error and retry
            time.sleep(0.1)

    def release(self, lock_name: str):
        self.collection_locks.delete_one({"_id": lock_name})
