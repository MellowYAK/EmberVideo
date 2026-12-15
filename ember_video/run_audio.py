"""Standalone synthesis entry point; the game bridge is a separate service."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
sys.argv=['voice_server.py','--offline']
if __name__=='__main__':
    from voice_server import main
    main()
