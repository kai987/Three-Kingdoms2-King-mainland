import cProfile
import pstats
import sys
from inputs import session
s = session(int(sys.argv[1]), new='--new' in sys.argv)
p = cProfile.Profile()
for i in range(3):
    p.runcall(s.command, 'observe_turn', {}, s.revision)
p.dump_stats(sys.argv[2])
pstats.Stats(p).strip_dirs().sort_stats('cumtime').print_stats(100)
