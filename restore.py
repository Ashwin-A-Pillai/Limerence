"""Restore only the three known candidate files if the cluster retained only the GW02 review."""
import sys,zipfile,tempfile
from pathlib import Path
from stage import PINS,sha,stage,require
def restore(archive,dest):
    dest=Path(dest).resolve()
    require(not dest.exists(),'Use a fresh destination directory')
    with tempfile.TemporaryDirectory(dir=dest.parent) as work,zipfile.ZipFile(archive) as z:
        source=Path(work)/'pred'
        source.mkdir()
        for name,pin in PINS.items():
            key='MoSSe_SOC/'+name
            require(z.namelist().count(key)==1 and z.getinfo(key).file_size<=4_000_000,'Unrecognized review')
            (source/name).write_bytes(z.read(key))
            require(sha(source/name)==pin,'Wrong prediction '+name)
        stage(source,None,Path(work)/'verify')
        source.rename(dest)
    print(dest)
if __name__=='__main__': restore(*sys.argv[1:])
