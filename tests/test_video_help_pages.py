import json
import asyncio
import httpx
from fastapi import FastAPI
from ember_video import help_pages as pages


def test_help_catalogs_and_navigation():
    for lang in ('ru','he'):
        output=pages.render('help',lang)
        assert f'lang="{lang}"' in output
        assert 'dir="rtl"' in output if lang=='he' else 'dir="ltr"' in output
        for section in pages.SECTIONS:
            for suffix in ('title','body'):
                key='ui.local_voice.docs_'+section+'_'+suffix
                assert key in pages.CATALOGS[lang]
                assert key not in output
        assert output.count('<article')==len(pages.SECTIONS)
        # Navigation and language come from the menu shared by every page.
        assert '/shell.js' in output
    assert "'/about'" in (pages.ROOT/'ember_video/shell.js').read_text(encoding='utf8')


def test_about_uses_all_registered_releases():
    rows=json.loads((pages.ROOT/'app/guide_releases.json').read_text(encoding='utf8'))
    for lang in ('ru','he'):
        output=pages.render('about',lang)
        assert output.count('<details id="v')==len(rows)
        assert (pages.ROOT/'VERSION').read_text().strip() in output
        for row in rows:
            assert 'id="v'+row['version']+'"' in output
            for key in ('added','changed','compatibility'):
                assert row[key] not in output
        assert '/help/readme' in output


def test_routes_read_only_and_invalid_locale():
    async def check():
        app=FastAPI();app.include_router(pages.router)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as c:
            for path in ('/help?lang=he','/about?lang=ru','/help/style.css','/help/readme'):
                response=await c.get(path)
                assert response.status_code==200
            assert (await c.get('/help?lang=bad')).status_code==422
            assert (await c.post('/about')).status_code==405
    asyncio.run(check())
