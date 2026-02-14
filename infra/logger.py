import logging
import os
from logging.handlers import RotatingFileHandler

def setup_logger(log_file: str = "app.log", level: str = "INFO"):
    logger = logging.getLogger("SmartCourseOrganizer")
    logger.setLevel(getattr(logging, level.upper()))

    # Formatter
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    # File Handler
    file_handler = RotatingFileHandler(log_file, maxBytes=1024*1024, backupCount=5)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # Console Handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger

def get_logger():
    return logging.getLogger("SmartCourseOrganizer")
