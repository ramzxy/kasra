"""Generate WOFF2 and run OTS on both formats, abort on any failed check."""

from pathlib import Path
import ots, sys
from fontTools.ttLib.woff2 import compress, decompress
from fontTools.ttLib import TTFont
import io

font = Path(
    sys.argv[1]
    if len(sys.argv) > 1
    else Path(__file__).resolve().parents[1] / "docs/fonts/Kasra.ttf"
)
web = font.with_suffix(".woff2")
compress(font, web)
for path in [font, web]:
    result = ots.sanitize(str(path), capture_output=True, check=True)
    print(path, path.stat().st_size, result.stdout.decode().strip())
buf = io.BytesIO()
decompress(web, buf)
buf.seek(0)
assert TTFont(buf).getTableData("GSUB") == TTFont(font).getTableData("GSUB")
