from pathlib import Path
import copy,json,tempfile,unittest
from review import build,select,extract,validate_decisions,import_decisions,app
ROOT=Path(__file__).resolve().parents[1]
class ReviewTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name);self.out=self.base/'pack';build(ROOT/'fixtures/manifest.json',ROOT/'fixtures/quotas.json',self.out);self.pack=json.loads((self.out/'pack.json').read_text());self.good={'revision':self.pack['revision'],'decisions':[{'id':'alpha','label':'accept','note':'original review'}]}
 def test_quota_demo_and_unreviewed(self):self.assertEqual([r['id'] for r in self.pack['records']],['delta','alpha','bravo']);self.assertEqual(validate_decisions(self.pack,self.good)['summary'],{'selected':3,'reviewed':1,'unreviewed':2})
 def test_stale_revision(self):
  self.good['revision']='0'*64
  with self.assertRaises(ValueError):validate_decisions(self.pack,self.good)
 def test_duplicate_decision(self):
  self.good['decisions']*=2
  with self.assertRaises(ValueError):validate_decisions(self.pack,self.good)
 def test_unknown_id(self):
  self.good['decisions'][0]['id']='not-selected'
  with self.assertRaises(ValueError):validate_decisions(self.pack,self.good)
 def test_unsupported_label(self):
  self.good['decisions'][0]['label']='maybe'
  with self.assertRaises(ValueError):validate_decisions(self.pack,self.good)
 def test_note_limit(self):
  self.good['decisions'][0]['note']='x'*201
  with self.assertRaises(ValueError):validate_decisions(self.pack,self.good)
 def test_unknown_field(self):
  self.good['decisions'][0]['extra']='x'
  with self.assertRaises(ValueError):validate_decisions(self.pack,self.good)
 def test_zero_decisions_keep_all_unreviewed(self):self.good['decisions']=[];self.assertEqual(validate_decisions(self.pack,self.good)['summary']['unreviewed'],3)
 def test_overlarge_quota(self):
  records=self.pack['records']
  with self.assertRaises(ValueError):select(records,{'docs':3,'catalog':1})
 def test_missing_stratum_quota(self):
  with self.assertRaises(ValueError):select(self.pack['records'],{'docs':1})
 def test_source_change_changes_revision(self):
  manifest=json.loads((ROOT/'fixtures/manifest.json').read_text());manifest['pages'][0]['html']='changed.html';file=self.base/'manifest.json';file.write_text(json.dumps(manifest));(self.base/'changed.html').write_text((ROOT/'fixtures/records.html').read_text().replace('Original clear record','Changed original record'))
  build(file,ROOT/'fixtures/quotas.json',self.base/'changed');other=json.loads((self.base/'changed/pack.json').read_text());self.assertNotEqual(other['revision'],self.pack['revision'])
 def test_html_embedding_round_trip_and_no_script_breakout(self):
  from capture import script_json
  value={'text':'</script><img src=x onerror=alert(1)>'};encoded=script_json(value);self.assertNotIn('</script>',encoded);self.assertEqual(json.loads(encoded),value)
 def test_import_and_output_refusal(self):
  file=self.base/'annotations.json';file.write_text(json.dumps(self.good));out=self.base/'import';r=import_decisions(self.out/'pack.json',file,out);self.assertEqual(r['summary']['reviewed'],1)
  with self.assertRaises(FileExistsError):import_decisions(self.out/'pack.json',file,out)
 def test_pack_output_refused(self):
  with self.assertRaises(FileExistsError):build(ROOT/'fixtures/manifest.json',ROOT/'fixtures/quotas.json',self.out)
if __name__=='__main__':unittest.main()
