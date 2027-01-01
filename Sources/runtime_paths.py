"""Relocatable bundled tools; never choose an external interpreter or encoder."""
from pathlib import Path
RESOURCES=Path(__file__).resolve().parent
PYTHON=RESOURCES/'Python'/'bin'/'python3.14'
OSV=RESOURCES/'OSV2MKV'/'osv2mkv'
MP4BOX=RESOURCES/'GPAC'/'bin'/'MP4Box'
ADAPTER=RESOURCES/'adapter'
SYSTEM_PATH='/usr/bin:/bin:/usr/sbin:/sbin'
