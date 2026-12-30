import logging
from pathlib import Path
from logging.handlers import RotatingFileHandler

def setup_logging(level=logging.INFO):
    "Configure Console and file logging"
    
    project_root = Path(__file__).resolve().parents[2]
    log_dir = project_root/"logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    
    logger=logging.getLogger("src")
    logger.setLevel(level)
    logger.propagate=False
    
    #Prevent duplicate handlers
    if logger.handlers:
        return logger
    
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    )
    #Console Logging
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    
    #File logging
    file_handler = RotatingFileHandler(
        log_dir /"pipeline.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    return logger