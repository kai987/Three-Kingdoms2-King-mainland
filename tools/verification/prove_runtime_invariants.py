# /// script
# requires-python = ">=3.10"
# dependencies = ["z3-solver==4.13.4.0"]
# ///
"""Run with uv run tools/verification/prove_runtime_invariants.py."""
from pathlib import Path
import sys
from types import FunctionType

from z3 import BitVec, BitVecVal, Extract, If, Ints, Or, Solver, ZeroExt, unsat

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'source'))
from remake.siege import _neighbors
from remake.logistics_rules import cargo_loss, LOSS_SCALE

width, height = 16, 10
size = width * height
occupied = BitVec('occupied', size)
expected = BitVecVal(0, size)
for y in range(height):
    for x in range(width):
        output = BitVecVal(0, 1)
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height:
                i = nx + width * ny
                output |= Extract(i, i, occupied)
        expected |= ZeroExt(size - 1, output) << (x + width * y)

# Nonnegative Python integers have zero high bits. An extra 17 bits fit the
# largest left shift and keep the sign bit zero at every right shift.
actual = _neighbors(ZeroExt(17, occupied))
solver = Solver()
solver.add(actual != ZeroExt(17, expected))
status = solver.check()
if status != unsat:
    raise SystemExit(f'Adjacency proof failed: {status}, {solver.model()}')
print(f'{status}: orthogonal neighbors agree on all 2^{size} board masks')

# Execute the production function with its two integer builtins interpreted
# symbolically. Euclidean division/remainder agree with Python for positive scale.
symbolic = FunctionType(cargo_loss.__code__, {
    **cargo_loss.__globals__, 'divmod': lambda a, b: (a / b, a % b),
    'min': lambda a, b: If(a <= b, a, b)})
stock, rate, carry = Ints('stock rate carry')
loss, next_carry = symbolic(stock, rate, carry)
solver = Solver()
solver.set(timeout=30_000)
solver.add(stock >= 0, rate >= 0, rate <= LOSS_SCALE, carry >= 0, carry < LOSS_SCALE)
solver.add(Or(loss < 0, loss > stock, next_carry < 0, next_carry >= LOSS_SCALE,
              loss * LOSS_SCALE + next_carry != stock * rate + carry))
status = solver.check()
if status != unsat:
    raise SystemExit(f'Cargo proof failed: {status}')
print('unsat: cargo loss is bounded and exactly accounts for fractional carry')

# The accepted city count is closed and finite. Exhaustion is an exact proof here.
from remake import command_books as books
for schema in (books.LEGACY_SCHEMA, books.PREVIOUS_SCHEMA, books.SCHEMA):
    grants = [books.total(c, schema=schema) for c in range(513)]
    cap = 13 if schema == books.LEGACY_SCHEMA else 40
    if grants != sorted(grants) or grants[0] != 0 or max(grants) != cap:
        raise SystemExit(f'Command book monotonicity or cap failed for {schema}')
    if schema != books.LEGACY_SCHEMA and grants.index(40) != 42:
        raise SystemExit(f'Incorrect first capped city count for {schema}')
print('exhaustive: grant monotonicity and caps for all 1539 supported schema/city-count pairs')
