"""Best-effort bibliographic fallback; never changes citations or evidence."""
import asyncio
import re
import httpx

ENDPOINT = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi'

def missing_title(ref):
    return not ref.get('title') or bool(re.fullmatch(r'(?:PMID|PubMed)\s*:?\s*\d+', str(ref['title']), re.I))

def needs_metadata(ref):
    return missing_title(ref) or not ref.get('authors') or not ref.get('journal') or not (ref.get('date') or ref.get('year'))

async def enrich_references(refs, *, transport=None):
    """One bounded batch, exact PMID matches, fill-only; upstream failure is harmless."""
    wanted = {str(r.get('pmid', '')).strip() for r in refs if isinstance(r, dict) and needs_metadata(r)}
    ids = sorted(p for p in wanted if re.fullmatch(r'[1-9]\d{0,8}', p))[:100]
    if not ids:
        return
    try:
        async with asyncio.timeout(5):
            async with httpx.AsyncClient(transport=transport, timeout=4, trust_env=False) as client:
                response = await client.get(ENDPOINT, params={'db':'pubmed','id':','.join(ids),'retmode':'json'})
                response.raise_for_status()
                if len(response.content) > 2_000_000:
                    return
                result = response.json().get('result', {})
                if not isinstance(result, dict):
                    return
        for ref in refs:
            pmid = str(ref.get('pmid', '')).strip()
            item = result.get(pmid)
            if pmid not in ids or not isinstance(item, dict) or str(item.get('uid')) != pmid or item.get('error'):
                continue
            fields = {'title':item.get('title'), 'journal':item.get('fulljournalname') or item.get('source'),
                      'date':item.get('pubdate'),
                      'authors':[a['name'] for a in item.get('authors', []) if isinstance(a, dict) and isinstance(a.get('name'), str)]}
            year = re.search(r'\b\d{4}\b', str(fields['date'] or ''))
            if year: fields['year'] = year.group()
            for key, value in fields.items():
                if value and (not ref.get(key) or (key == 'title' and missing_title(ref))):
                    ref[key] = value
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, AttributeError):
        return
