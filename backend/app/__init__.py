"""ASE FastAPI application, imported from the repository root."""

import sys
from pathlib import Path

# fraction-solver is a separate tool, not an installed package. Its `la` package goes on the path
# here, once, before any backend module imports it (pytest.ini does the same for the tests).
FRACTION_SOLVER = Path(__file__).resolve().parents[2] / "fraction-solver"
if str(FRACTION_SOLVER) not in sys.path:
    sys.path.insert(0, str(FRACTION_SOLVER))
