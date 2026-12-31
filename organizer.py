"""
organizer.py
------------
Categorises and moves incoming files into the correct sub-folder
under organized/.
"""

import logging
import shutil
from pathlib import Path

import config
import utils

logger = logging.getLogger(__name__)


def get_category(path: Path) -> str:
    """
    Return the category sub-folder name for the given file based on
    its extension.  Falls back to *config.DEFAULT_CATEGORY*.
    """
    ext = path.suffix.lower()
    return config.FILE_TYPE_MAPPINGS.get(ext, config.DEFAULT_CATEGORY)


def organize_file(path: Path, dry_run: bool = False) -> Path | None:
    """
    Move *path* into the appropriate category sub-folder.

    Parameters
    ----------
    path    : source file to organise
    dry_run : if True, log what *would* happen but don't touch the filesystem

    Returns
    -------
    The destination Path on success, or None on failure.
    """
    if not path.exists():
        logger.error("Cannot organise — file not found: %s", path)
        return None

    category = get_category(path)
    dest_dir = config.ORGANIZED_FOLDER / category
    dest_path = utils.unique_destination(dest_dir, path.name)

    if dry_run:
        logger.info(
            "[DRY-RUN] Would move '%s' → %s/%s",
            path.name,
            category,
            dest_path.name,
        )
        return dest_path

    try:
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(dest_path))
        logger.info(
            "Moved '%s' → organized/%s/%s",
            path.name,
            category,
            dest_path.name,
        )
        return dest_path

    except PermissionError:
        logger.error(
            "Permission denied while moving '%s'. "
            "Is another process holding the file?",
            path.name,
        )
    except OSError as exc:
        logger.error("OS error while moving '%s': %s", path.name, exc)

    return None
