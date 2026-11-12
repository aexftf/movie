import json,os,sys,stat,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'deploy'))
import storage_guard as g
import storage_patch

class GuardTests(unittest.TestCase):
    def test_missing_disk_blocks_read_and_write(self):
        for endpoint in ['/api/drama-state','/api/upload','/api/drama-delete','/api/drama-retry']:
            result=[]
            h=SimpleNamespace(path=endpoint,send_json=lambda code,data:result.append(code))
            with patch.object(g,'assert_storage',side_effect=RuntimeError('not mounted')):
                g.guard(lambda h: self.fail('must not touch data'))(h)
            self.assertEqual(result,[503])
    def test_unrelated_requests_still_work(self):
        h=SimpleNamespace(path='/api/profile')
        with patch.object(g,'assert_storage',side_effect=RuntimeError()):
            self.assertEqual(g.guard(lambda h:42)(h),42)
    def test_wrong_device(self):
        with patch.object(Path,'read_text',return_value=json.dumps({'mount':'/data','uuid':'expected'})),patch.object(os.path,'ismount',return_value=True),patch.object(os,'stat',side_effect=[SimpleNamespace(st_mode=stat.S_IFBLK,st_rdev=8),SimpleNamespace(st_dev=9)]):
            with self.assertRaises(RuntimeError):g.assert_storage()
    def test_healthy_disk_and_readonly_disk(self):
        for readonly in [False,True]:
            with patch.object(Path,'read_text',return_value=json.dumps({'mount':'/data','uuid':'expected'})),patch.object(os.path,'ismount',return_value=True),patch.object(os,'stat',side_effect=[SimpleNamespace(st_mode=stat.S_IFBLK,st_rdev=8),SimpleNamespace(st_dev=8)]),patch.object(os,'ST_RDONLY',1,create=True),patch.object(os,'statvfs',return_value=SimpleNamespace(f_flag=int(readonly),f_blocks=100,f_frsize=4096,f_bavail=20),create=True):
                if readonly:
                    with self.assertRaises(RuntimeError):g.assert_storage()
                else:
                    self.assertEqual(g.assert_storage(),{'ok':True,'totalBytes':409600,'availableBytes':81920})
    def test_valid_catalog_backup_preserves_original(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'state.json';raw=b'{"dramas":[{"id":"existing"}]}'
            p.write_bytes(raw)
            with patch.object(g,'STATE',p),patch.object(g,'last_backup',0),patch.object(g.time,'monotonic',return_value=500):
                g.backup_catalog();g.backup_catalog()
                copies=list((p.parent/'catalog-backups').glob('catalog-*.json'))
                self.assertEqual(len(copies),1)
                self.assertEqual(copies[0].read_bytes(),raw)
                self.assertEqual(p.read_bytes(),raw)
    def test_bad_catalog_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'state.json';p.write_text('{broken')
            with patch.object(g,'STATE',p),patch.object(g,'assert_storage',return_value={'ok':True}):
                result=[];h=SimpleNamespace(path='/api/drama-state',send_json=lambda code,data:result.append(code))
                g.guard(lambda h:self.fail('catalog must remain unchanged'))(h)
                self.assertEqual(result,[503]);self.assertEqual(p.read_text(),'{broken')
    def test_patcher_retains_manual_delete_and_preserves_failed_source(self):
        source=(Path(__file__).resolve().parents[1]/'deploy/upload-server.py').read_text(encoding='utf-8')
        output=storage_patch.patch(source)
        self.assertIn('try: os.remove(target)',output)
        self.assertNotIn('                        os.remove(target)',output)
        self.assertNotIn('                            os.remove(path)',output)
        self.assertEqual(output,storage_patch.patch(output))

if __name__=='__main__':unittest.main()
