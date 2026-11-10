from ember_video import windows_shell

def test_ps7_selected_when_available(monkeypatch):
    monkeypatch.setattr(windows_shell.shutil,'which',lambda _:r'C:/PS7/pwsh.exe')
    assert windows_shell.powershell_executable()==r'C:/PS7/pwsh.exe'

def test_builtin_fallback_without_path(monkeypatch,tmp_path):
    shell=tmp_path/'System32/WindowsPowerShell/v1.0/powershell.exe'
    shell.parent.mkdir(parents=True);shell.touch()
    monkeypatch.setenv('SystemRoot',str(tmp_path))
    monkeypatch.setattr(windows_shell.shutil,'which',lambda _:None)
    assert windows_shell.powershell_executable()==str(shell)

def test_missing_both_is_explicit(monkeypatch,tmp_path):
    import pytest
    monkeypatch.setenv('SystemRoot',str(tmp_path))
    monkeypatch.setattr(windows_shell.shutil,'which',lambda _:None)
    with pytest.raises(FileNotFoundError,match='PowerShell'):
        windows_shell.powershell_executable()
