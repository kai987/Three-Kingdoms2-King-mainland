"""Keep a local shoreline correction local across lossy map encodes."""
from hashlib import sha256
import json
from pathlib import Path

SURVEY = Path(__file__).parent/'map-source/jinzhou-survey.json'


def retain_outside(cells, name):
    """Keep reviewed cell values outside the isthmus on this exact raster only.

    Distant WebP rounding can flip a cliff cost or a single blue pixel. A new
    survey must not inherit corrections keyed to a different terrain raster.
    """
    record = json.loads(SURVEY.read_text())[name]
    if sha256(cells.tobytes()).hexdigest() == record['raster']:
        for index, value in record['outside']:
            cells.flat[index] = value
