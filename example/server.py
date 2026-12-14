"""WI に接続する Mac で起動する。起動だけでは測定しない。"""

from pathlib import Path

from x_logger import XLogger

from wi5000.config import Config
from wi5000.server_grpc import wi5000_grpc_server

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    config_path = root / "config_wi5000.yml"
    config = Config(config_path)
    log_dir = config.SERVER_LOG_DIR
    if log_dir is None or not log_dir.is_dir():
        log_dir = Path.cwd()
    log_path = log_dir / "server.log"
    logger = XLogger(
        log_level=config.LOGGER_LEVEL,
        logger_name=config.SERVER_LOGGER_NAME,
        log_mode="rotate",
        log_name=log_path,
        backup_count=30,
    )
    if config.SERVER_LOG_DIR is not None and config.SERVER_LOG_DIR != log_dir:
        logger.warning(
            f"Log directory unavailable: {config.SERVER_LOG_DIR}. Using {log_path}",
        )
    logger.info(f"Starting WI-5000 gRPC server, config={config_path}")
    logger.info(
        f"Log={log_path}, logger={config.SERVER_LOGGER_NAME}, level={config.LOGGER_LEVEL}",
    )
    logger.info(f"Client target={config.SERVER_IP}:{config.SERVER_PORT}")
    logger.info(
        f"WI TCP={config.WI_IP}:{config.WI_PORT}, timeout={config.WI_TIMEOUT}s, "
        f"delimiter={config.WI_DELIMITER}, WI FTP port={config.FTP_PORT}",
    )
    logger.info(
        f"FTP receiver={config.RECEIVER_IP}:{config.RECEIVER_PORT}, "
        f"format={config.FORMAT_FILE}",
    )
    wi5000_grpc_server(
        config=config,
        save_dir=root / "server_results",
        logger=logger,
    )
