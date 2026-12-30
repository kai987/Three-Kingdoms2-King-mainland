"""Repeat the 5.48 network protocol, comparing the installed 5.53 water with 5.54."""
from areas import root,out,setup,np
from unittest.mock import patch
r=setup()
def field(path):return np.memmap(path,'<i2','r',shape=r.size)
with patch.object(r,'load_old',return_value=field('build/m548/shore.raw')):
    import audit
audit.out=out
audit.new=field(root/'shore.raw')
audit.check_network()
