import os
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, Field

from leettools.common import exceptions
from leettools.common.logging import logger
from leettools.common.utils import config_utils, file_utils
from leettools.common.utils.dotenv_utils import load_dotenv_chain
from leettools.common.utils.obj_utils import ENV_VAR_PREFIX, add_env_var_constants


@add_env_var_constants
class CommonSettings(BaseModel):
    """
    Settings shared by the leettools.common package and any downstream applications.

    Holds only the configuration consumed by code inside leettools.common (DuckDB
    paths, MongoDB connection, lock collection names, log/data roots, default
    language, default emailer) plus the generic env-var loading machinery used by
    the whole settings hierarchy. Application-specific settings should live in a
    subclass such as ``SystemSettings``.
    """

    # The env-var name used to locate the application home directory and the
    # default subdirectory under the user's home. Subclasses may override these
    # to use a different brand without touching the loading logic.
    HOME_ENV_VAR: ClassVar[str] = "LEET_HOME"
    HOME_DIR_DEFAULT: ClassVar[str] = ".leettools"

    env_file: str = ""
    is_production: bool = False
    is_test: bool = False

    # Roots
    DATA_ROOT: str = Field("", description="The root directory for all the data")
    LOG_ROOT: str = Field("", description="The root directory for all the logs")

    # Storage backend selector used by db_lock and similar factories.
    DOC_STORE_TYPE: str = Field("duckdb", description="The type of the document store")

    # DuckDB
    DUCKDB_PATH: str | None = Field(None, description="The default path for the DuckDB database")
    DUCKDB_FILE: str = Field("duckdb.db", description="The default file for the DuckDB database")

    # MongoDB
    MONGO_USER: str | None = Field(None, description="The default user for the MongoDB database")
    MONGO_PASSWD: str | None = Field(
        None, description="The default password for the MongoDB database"
    )
    MONGO_HOST: str = Field("localhost", description="The default host for the MongoDB database")
    MONGO_PORT: int = Field(27017, description="The default port for the MongoDB database")
    MONGO_URI: str | None = Field(None, description="The default URI for the MongoDB database")

    # Default core database file/db name.
    DB_CORE: str = Field("core", description="The default core database for the system")

    # Lock collection name shared by all DBLock backends.
    COLLECTION_LOCKS: str = Field(
        "locks", description="The default locks collection for the system"
    )

    # Generic system-level config used by api_router_base / emailer.
    DEFAULT_LANGUAGE: str = Field("en", description="The default language for the system")
    DEFAULT_EMAILER: str = Field("emailer_mailgun", description="The default emailer to use")

    # Fallback context window used by ModelInfoManager when a model is not in
    # the context-size map. Lives here so common code (model_info) can read it
    # without reaching into the application-level SystemSettings.
    DEFAULT_CONTEXT_LIMIT: int = Field(
        16385, description="The default LLM context window in tokens"
    )

    def initialize(
        self, env_file_path: str | None = None, override: bool = False
    ) -> "CommonSettings":
        """
        Load environment variables from a .env file (unless disabled via
        ``EDS_LOAD_DOTENV=false``), then walk all declared model fields and set
        them from ``EDS_<FIELD_NAME>`` environment variables. Finally apply the
        common derived defaults (data/log roots, DuckDB and MongoDB URIs).

        Subclasses can override ``_apply_derived_defaults`` to add their own
        post-load defaults without re-implementing the env-loading loop.
        """
        if env_file_path is None:
            env_file_path = self.env_file
        else:
            self.env_file = env_file_path

        logger().debug("Initializing settings with default values.")
        logger().debug(f"Loading environment variables from .env file: {env_file_path}")

        if env_file_path and config_utils.value_to_bool(os.environ.get("EDS_LOAD_DOTENV", "true")):
            load_dotenv_chain(env_file_path, override=override)
        else:
            logger().debug("Skipping dotenv loading: no env file or EDS_LOAD_DOTENV is false.")

        self._set_home_roots()
        self._load_fields_from_env()
        self._log_run_mode()
        self._apply_derived_defaults()

        logger().debug("Finished initializing settings.")
        return self

    def _set_home_roots(self) -> None:
        """Resolve DATA_ROOT and LOG_ROOT, defaulting to ``$HOME/<HOME_DIR_DEFAULT>``."""
        home_value = os.environ.get(self.HOME_ENV_VAR, None)
        if not home_value:
            home_value = str(Path.home() / self.HOME_DIR_DEFAULT)
            logger().debug(
                f"The {self.HOME_ENV_VAR} env var is not set. Using {home_value} as default."
            )
        else:
            logger().debug(
                f"The {self.HOME_ENV_VAR} env var is set to {home_value}. "
                "Using it as the home directory."
            )

        if not os.path.exists(home_value):
            logger().info(f"Creating the home directory: {home_value}")
            os.makedirs(home_value)

        eds_data_root = os.environ.get(f"{ENV_VAR_PREFIX}DATA_ROOT", "")
        eds_log_root = os.environ.get(f"{ENV_VAR_PREFIX}LOG_ROOT", "")
        if not eds_data_root:
            os.environ[f"{ENV_VAR_PREFIX}DATA_ROOT"] = f"{home_value}/data"
            self.DATA_ROOT = f"{home_value}/data"
        else:
            self.DATA_ROOT = eds_data_root

        if not eds_log_root:
            os.environ[f"{ENV_VAR_PREFIX}LOG_ROOT"] = f"{home_value}/logs"
            self.LOG_ROOT = f"{home_value}/logs"
        else:
            self.LOG_ROOT = eds_log_root

    def _load_fields_from_env(self) -> None:
        """Populate every declared field from ``EDS_<FIELD_NAME>`` env vars."""
        for field_name in self.model_fields.keys():
            if field_name in self.__class_vars__:
                continue

            env_var_name = f"{ENV_VAR_PREFIX}{field_name.upper()}"
            env_var = os.environ.get(env_var_name, None)
            if env_var is None:
                continue

            field_info = self.model_fields[field_name]
            if field_info.annotation is bool:
                final_value = config_utils.value_to_bool(env_var)
            elif field_info.annotation is int:
                final_value = int(env_var)
            elif field_info.annotation is Path:
                final_value = Path(env_var)
            elif field_info.annotation is float:
                final_value = float(env_var)
            else:
                final_value = env_var

            redact = file_utils.redact_api_key(env_var)
            logger().noop(f"Setting from env variable: {field_name}={redact}", noop_lvl=2)
            setattr(self, field_name, final_value)

    def _log_run_mode(self) -> None:
        if self.is_production:
            logger().info("Current system is running in production mode per EDS_IS_PRODUCTION.")
        else:
            logger().info("Current system is running in development mode.")

        if self.is_test:
            logger().info("Current system is running in test mode.")

    def _apply_derived_defaults(self) -> None:
        """Apply derived defaults whose values depend on other fields."""
        if self.DUCKDB_PATH is None:
            self.DUCKDB_PATH = self.DATA_ROOT + "/duckdb"

        if self.MONGO_URI is None:
            self.MONGO_URI = (
                f"mongodb://{self.MONGO_USER}:{self.MONGO_PASSWD}"
                f"@{self.MONGO_HOST}:{self.MONGO_PORT}"
            )

    def check_required_vars(self) -> None:
        """Validate that mandatory roots are set; subclasses may extend this."""
        err_msgs = []
        if not self.DATA_ROOT:
            err_msgs.append(
                "Required variable DATA_ROOT is not set. "
                f"Set the environment variable {ENV_VAR_PREFIX}DATA_ROOT or {self.HOME_ENV_VAR}."
            )
        if not self.LOG_ROOT:
            err_msgs.append(
                "Required variable LOG_ROOT is not set. "
                f"Set the environment variable {ENV_VAR_PREFIX}LOG_ROOT or {self.HOME_ENV_VAR}."
            )
        if err_msgs:
            raise exceptions.ParametersValidationException(err_msgs)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.__dict__})"
