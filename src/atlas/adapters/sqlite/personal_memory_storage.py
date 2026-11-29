"""Preparación del archivo SQLite privado de memoria personal."""

import os
import stat
from pathlib import Path

from atlas.core.errors import ContractError


def prepare_personal_memory_database_path(path: str | Path) -> Path:
    """Prepara un archivo regular privado sin seguir symlinks ni cambiar el directorio."""
    target = Path(path).expanduser()
    if not target.is_absolute():
        raise ContractError("la ruta de memoria personal debe ser absoluta")

    try:
        directory_info = target.parent.lstat()
        if not stat.S_ISDIR(directory_info.st_mode):
            raise ContractError("el directorio de memoria personal no puede ser symlink")
        if hasattr(os, "getuid") and directory_info.st_uid != os.getuid():
            raise ContractError("el directorio de memoria personal pertenece a otro usuario")
        if directory_info.st_mode & 0o077:
            raise ContractError("el directorio de memoria personal debe ser privado (0700)")

        directory_fd = os.open(
            target.parent,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
        )
        try:
            flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
            file_fd = os.open(target.name, flags, 0o600, dir_fd=directory_fd)
            try:
                file_info = os.fstat(file_fd)
                if not stat.S_ISREG(file_info.st_mode):
                    raise ContractError("la base de memoria personal debe ser un archivo regular")
                if hasattr(os, "getuid") and file_info.st_uid != os.getuid():
                    raise ContractError("la base de memoria personal pertenece a otro usuario")
                os.fchmod(file_fd, 0o600)
            finally:
                os.close(file_fd)
        finally:
            os.close(directory_fd)
    except OSError as exc:
        raise ContractError("no se pudo preparar el archivo privado de memoria personal") from exc

    return target
