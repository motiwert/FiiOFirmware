"""Exercise the DISC V2.73 menu code with LVGL calls recorded instead of drawn."""
import hashlib
import json
import struct
import subprocess
import sys
import unittest

from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_LITTLE_ENDIAN, UC_MODE_MIPS32, UC_HOOK_CODE
from unicorn.mips_const import (
    UC_MIPS_REG_A0 as A0, UC_MIPS_REG_A1 as A1, UC_MIPS_REG_A2 as A2,
    UC_MIPS_REG_A3 as A3, UC_MIPS_REG_PC as PC, UC_MIPS_REG_SP as SP,
    UC_MIPS_REG_RA as RA, UC_MIPS_REG_V0 as V0, UC_MIPS_REG_S1 as S1,
)


EXIT = 0x9ff000
STACK = 0x9fe000
ENGLISH = '314495cedf0f47f161a32919a1d8fd469b83eea75af818b47084989d4eaef480'
