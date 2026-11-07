"""Compatibility import; implementation belongs to Ember Video."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ember_video import voice_server as implementation
sys.modules[__name__]=implementation
if __name__=='__main__':implementation.main()
