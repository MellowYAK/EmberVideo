"""Offline RC31 tests. Run with Python 3.12, no Windows installers or network."""
import contextlib, io, json, os, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import component_state as cs
import online_setup as setup
import setup_media_packs as media

def quiet(*args,**kwargs):pass

class Repair(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.state=self.root/'.tools/setup'
        self.state.mkdir(parents=True)
        for module in (cs,setup):
            for key,value in list(vars(module).items()):
                if isinstance(value,Path) and value.is_relative_to(ROOT):
                    self.enterContext(patch.object(module,key,self.root/value.relative_to(ROOT)))
        self.enterContext(patch.dict(os.environ))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(setup,'FOCUSED',True))
        self.enterContext(patch.object(setup,'prepared_voice',set()))
        self.enterContext(patch.object(setup,'journal',cs.Journal(quiet),create=True))
        self.enterContext(patch.object(setup,'run',side_effect=AssertionError('unexpected external process')))
        self.enterContext(patch.object(setup,'fetch',side_effect=AssertionError('unexpected network')))
        self.enterContext(patch.object(setup,'event',quiet))
        self.enterContext(patch.object(setup,'packages',setup.packages))
        self.enterContext(patch.object(setup,'_packages',side_effect=AssertionError('global inventory')))
        self.enterContext(patch.object(setup,'DIRECT_SUMMARY',False))
        self.enterContext(patch.object(setup,'RUN_DIR',self.state))
        self.enterContext(patch.object(setup,'LOW_RESOURCE',False))
        self.enterContext(patch.object(setup,'WORK_TEMP',None))
        self.enterContext(patch.object(setup,'CURRENT_STAGE','initializing'))
        self.enterContext(patch.object(setup,'VERSION',''))
        self.enterContext(patch.object(setup,'VERBOSE_PIP',False))
    def execute(self,models='none',packs='none',extra=()):
        run=self.state/'runs/test'
        with patch.object(sys,'argv',['setup','--focused','--components','core','--models',models,'--packs',packs,'--run-dir',str(run),*extra]):
            setup.main()
        return json.loads((run/'provisioning.json').read_text())
    def test_plan(self):
        old={'unrelated':{'files':{'missing.bin':'bad'}}}
        cs.persist(self.state/'installed-items.json',old)
        receipt=self.state/'online-install.json'
        prior={'version':'0.3.440-rc30','failed':['voice-cosyvoice'],'status':'installed_with_omissions'}
        cs.persist(receipt,prior)
        cases=[('cosyvoice',[],['shared-audio','espeech-runtime','voice-cosyvoice']),
               ('whisper',[],['shared-audio','model-whisper']),
               ('none',['--media-tools'],['media-tools']),
               ('whisper',['--media-tools'],['media-tools','shared-audio','model-whisper'])]
        (self.root/'requirements.txt').write_text('imageio-ffmpeg==1\nyt-dlp==2')
        exe=self.root/'.venv/Scripts/python.exe'
        exe.parent.mkdir(parents=True);exe.touch()
        for model,extra,expected in cases:
            with patch.object(cs.Inventory,'ready',return_value=True),patch.object(setup,'missing_pins',return_value=[]):
                r=self.execute(model,extra=extra)
            self.assertEqual(expected,r['completed'])
            self.assertEqual(set(r['outcomes'].values()),{'reused'})
            self.assertEqual(cs.read(receipt),prior)
            self.assertEqual(cs.read(self.state/'installed-items.json'),old)
            self.assertFalse((self.root/'missing.bin').exists())
    def test_voice_selection(self):
        path=Path('assets/local_voices/manifest.json')
        (self.root/path.parent).mkdir(parents=True)
        shutil.copy(ROOT/path,self.root/path)
        refs=list(media.voice_entries(self.root,{'voices-he'}))
        for item in refs:(self.root/path.parent/item['file']).touch()
        with patch.object(media,'digest') as digest:
            digest.side_effect=lambda p:next(x['sha256'] for x in refs if x['file']==p.name)
            r=self.execute(packs='voices-he')
        self.assertEqual(len(r['completed']),2)
        self.assertFalse((self.root/'VERSION').exists())
    def test_fresh_then_reuse_music(self):
        (self.root/'scripts').mkdir()
        shutil.copy(ROOT/'scripts/setup_media_packs.py',self.root/'scripts')
        self.assertEqual(self.execute(packs='music')['outcomes'],{'pack-music':'installed'})
        self.assertEqual(self.execute(packs='music')['outcomes'],{'pack-music':'reused'})
        self.assertFalse((self.root/'.venv').exists())
    def test_backup(self):
        folder=self.root/'env'
        deep=folder/('a'*120)/('b'*120)
        deep.mkdir(parents=True)
        data=deep/'weights.bin';data.write_bytes(b'original')
        cache=deep/'__pycache__';cache.mkdir();(cache/'x.pyc').touch()
        (deep/'standalone.pyc').touch()
        journal=cs.Journal(quiet)
        def fail(src,dst,**kwargs):
            Path(dst).mkdir();raise OSError('interrupted copy')
        with patch.object(shutil,'copytree',fail),self.assertRaises(OSError):journal.save(folder)
        self.assertFalse(journal.entries)
        self.assertFalse(list(journal.folder.iterdir()))
        journal.save(folder)
        data.write_bytes(b'changed')
        journal.restore()
        self.assertEqual(data.read_bytes(),b'original')
        self.assertFalse((cache/'x.pyc').exists())
        self.assertTrue((deep/'standalone.pyc').exists())
    def test_checksum(self):
        path=self.root/'large.bin';path.write_bytes(b'A'*2**24)
        cold=cs.Inventory('cpu',set(),quiet,quiet)
        expected=cold.hash(path)
        self.assertEqual(expected,cold.hash(path))
        warm=cs.Inventory('cpu',set(),quiet,quiet)
        warm.saved[path]=(cold.tokens[path],expected)
        self.assertEqual(expected,warm.hash(path))
        self.assertEqual(0,warm.checked_bytes)
        self.assertEqual(warm.hash(path),expected)
        print([(x.checked_bytes,x.scan_seconds,x.repeated_checks) for x in (cold,warm)],file=sys.stderr)
        stamp=path.stat().st_mtime_ns
        path.write_bytes(b'B'*2**24);os.utime(path,ns=(stamp,stamp))
        self.assertNotEqual(expected,warm.hash(path))
    def test_standard_and_low(self):
        setup.FOCUSED=False
        (self.root/'VERSION').write_text('0.3.440-rc31')
        for mode in ('standard','low'):
            args=['setup','--components','core','--models','none','--packs','none','--resource-mode',mode]
            with patch.object(sys,'argv',args),patch.object(cs.Inventory,'ready',return_value=True),patch.object(setup,'_packages',quiet),patch.object(setup,'require_space',quiet):
                setup.main()
            self.assertEqual(cs.read(self.state/'online-install.json')['completed'],['core'])
            self.assertEqual(setup.LOW_RESOURCE,mode=='low')
    def test_interrupted(self):
        cs.persist(self.state/'online-install.json',{'status':'interrupted','current_stage':'model-whisper'})
        with patch.object(cs.Inventory,'ready',return_value=True),patch.object(setup,'snapshot') as download,patch.object(cs.Inventory,'capture',return_value={'files':{}}):
            result=self.execute('whisper')
        download.assert_called_once()
        self.assertEqual(result['outcomes']['shared-audio'],'reused')
        self.assertNotEqual(result['outcomes']['model-whisper'],'reused')
    def test_wizard(self):
        src=(ROOT/'scripts/WindowsSetup.cs').read_text()
        self.assertIn('resourceMode="standard"',src)
        self.assertIn('chosen.Clear();models.Clear();packs.Clear();extras.Clear()',src)
        self.assertIn('page==1&&!focused&&!detected',src)
        self.assertIn('extras.Count==0){Close();return;}',src)
        self.assertIn('if(page==0&&!focused)',src)
        self.assertNotIn('DetectHardware();',src.split('Shown+=delegate')[1].split('string Found')[0])
if __name__=='__main__':unittest.main()
