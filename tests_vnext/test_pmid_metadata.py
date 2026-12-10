import copy
import unittest
import httpx
from pankagent_vnext.pmid_metadata import enrich_references

class MetadataTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_reference_skips_network(self):
        def handler(request): raise AssertionError('unnecessary lookup')
        refs=[dict(pmid='123',title='Original',authors=['A'],journal='J',year='2020')]
        before=copy.deepcopy(refs)
        await enrich_references(refs,transport=httpx.MockTransport(handler))
        self.assertEqual(refs,before)

    async def test_fill_only_exact_identity_and_one_batch(self):
        calls=[]
        def handler(request):
            calls.append(request)
            return httpx.Response(200,json={'result':{'123':{'uid':'123','title':'Real title','authors':[{'name':'Author'}],'fulljournalname':'Journal','pubdate':'2020 Jan'},'456':{'uid':'999','title':'Wrong paper'}}})
        refs=[dict(pmid='123',title='PMID 123',authors=[],number=7,url='original',journal='Keep journal'),dict(pmid='456',title='PMID 456'),dict(pmid='123',title='Keep title')]
        await enrich_references(refs,transport=httpx.MockTransport(handler))
        self.assertEqual(len(calls),1)
        self.assertEqual(refs[0],dict(pmid='123',title='Real title',authors=['Author'],number=7,url='original',journal='Keep journal',date='2020 Jan',year='2020'))
        self.assertEqual(refs[1]['title'],'PMID 456')
        self.assertEqual(refs[2]['title'],'Keep title')

    async def test_failures_preserve_references(self):
        for response in [httpx.Response(429),httpx.Response(200,text='not json'),httpx.Response(200,json={'result':[]})]:
            refs=[dict(pmid='123',title='PMID 123')];before=copy.deepcopy(refs)
            await enrich_references(refs,transport=httpx.MockTransport(lambda request:response))
            self.assertEqual(refs,before)

    async def test_invalid_ids_skipped(self):
        def handler(request): raise AssertionError('invalid PMID queried')
        await enrich_references([{'pmid':'https://bad'},{'pmid':''}],transport=httpx.MockTransport(handler))

if __name__=='__main__':unittest.main()
