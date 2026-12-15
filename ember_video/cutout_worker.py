"""CPU background removal using the already installed local model."""
import sys
from pathlib import Path
from PIL import Image
from rembg import new_session,remove
if __name__=='__main__':
    with Image.open(sys.argv[1]) as image:
        result=remove(image.convert('RGBA'),session=new_session('u2net',providers=['CPUExecutionProvider']))
        result.save(Path(sys.argv[2]))
