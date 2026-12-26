"""Resolve native AVR and host C compiler tools."""
import os
import shutil
from pathlib import Path


def tool(name):
    suffix = '.exe' if os.name == 'nt' else ''
    override = os.environ.get('AVR_BIN', '').strip()
    if override:
        candidate = Path(override) / (name + suffix)
        if candidate.is_file():
            return str(candidate)
        raise FileNotFoundError(f'AVR_BIN does not contain {candidate.name}: {override}')
    # Prefer the project's verified GCC 7.3 installations when available.
    default = (Path.home() / 'AppData/Local/Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin'
               if os.name == 'nt' else Path.home() / 'toolchains/avr-gcc-7.3/bin')
    candidate = default / (name + suffix)
    if candidate.is_file():
        return str(candidate)
    found = shutil.which(name + suffix)
    if found:
        return found
    raise FileNotFoundError(f'{name} was not found on PATH; install AVR GCC/binutils or set AVR_BIN to their native bin directory')


def host_compiler():
    return os.environ.get('HOST_CC') or shutil.which('gcc') or (
        'C:/mingw32/bin/gcc.exe' if os.name == 'nt' else 'cc')
