"""Natural Hebrew reading comes with the Hebrew engine and cannot be left out."""
from pathlib import Path
import sys
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/"scripts")]
import online_setup as setup
ROOT=Path(__file__).resolve().parents[1]

def test_hebrew_models_come_with_the_engine():
    assert setup.inseparable({'chatterbox','qwen'})=={'he-pronunciation'}
    assert setup.inseparable({'espeech'})==set()
    source=(ROOT/'scripts/online_setup.py').read_text(encoding='utf-8')
    # The plan is made after the rule is applied.
    assert source.index('models|=inseparable(models)')<source.index("add('model-he-pronunciation'")

def test_installer_shows_them_as_required():
    source=(ROOT/'scripts/WindowsSetup.cs').read_text(encoding='utf-8-sig')
    row=next(line for line in source.splitlines() if 'ModelRow(5,"he-pronunciation"' in line)
    assert row.strip().endswith('voice&&models.Contains("chatterbox"));')
