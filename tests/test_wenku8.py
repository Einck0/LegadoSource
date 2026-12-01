"""Offline guards and task-owned HTML for the separate fixed-client JVM probe.

These are synthetic schema fixtures, not captured Wenku8 pages. Python does not
execute XPath, JSoup or JavaScript. See docs/wenku8.md for the native evidence.
"""

import json
from pathlib import Path
import re
import unittest
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sources/wenku8.json"
BASE = "https://www.wenku8.net"


def wenku8_fixtures():
    def page(body):
        return '<html><head><meta http-equiv="Content-Type" content="text/html; charset=gbk"></head><body>' + body + '</body></html>'

    listing = page('''<div id="centerm"><table><tr><td>
      <div><div><a href="/book/1001.htm"><img src="/cover/1001.jpg"></a></div>
      <div><b><a href="/book/1001.htm" title="测试旅程">测试旅程</a></b>
      <p>作者:测试作者/分类:测试文库</p><p>简介:只属于第一本的简介。</p>
      <p><a href="/modules/article/addbookcase.php?bid=1001">加入书架</a></p></div></div>
      <div><div><img src="/cover/1002.jpg"></div><div>
      <b><a href="/book/1002.htm">另一段旅程</a></b>
      <p>作者:第二作者/分类:测试文库</p><p>简介:第二本。</p></div></div>
      </td></tr></table></div>''')
    detail = page('''<div id="centerl"><div id="content">
      <div><span><b>测试旅程</b></span></div><table>
      <tr><td>文库分类：测试文库</td><td>小说作者：测试作者</td></tr></table>
      <img src="/cover/1001.jpg"><span>内容简介：</span><span>这一段是详情简介。</span>
      <fieldset><a href="/novel/1/1001/index.htm">小说目录</a></fieldset>
      <a href="/modules/article/addbookcase.php?bid=1001">加入书架</a></div></div>''')
    toc = page('''<a href="../../book/1001.htm">作品详情</a><table class="css">
      <tr><td class="vcss" colspan="4">第一卷 出发</td></tr>
      <tr><td class="ccss"><a href="2001.htm">序章</a></td>
      <td class="ccss"><a href="2002.htm">第一章</a></td><td class="ccss">&nbsp;</td></tr>
      <tr><td class="vcss" colspan="4">第二卷 归来</td></tr>
      <tr><td class="ccss"><a href="2003.htm">终章</a></td></tr></table>
      <a href="index.htm">返回目录</a>''')
    chapter = page('''<h1>序章</h1><div id="content">第一段，保留中文。<br><br>
      第二段：<em>重要的话</em>。<br><img src="illustration.jpg" alt="插图">
      <script>document.write('不应成为正文');</script><style>.ad {color:red}</style></div>
      <div id="footlink"><a href="index.htm">目录</a><a rel="next" href="2002.htm">下一章哨兵</a></div>''')
    blocked = page('<h1>Attention Required!</h1><p>Sorry, you have been blocked</p>')
    return {
        'keyword': '测试旅程', 'listing': listing, 'detail': detail, 'toc': toc,
        'chapter': chapter, 'blocked': blocked,
        'expected': {
            'names': ['测试旅程', '另一段旅程'],
            'bookUrls': [BASE + '/book/1001.htm', BASE + '/book/1002.htm'],
            'author': '测试作者', 'intro': '只属于第一本的简介。',
            'tocUrl': BASE + '/novel/1/1001/index.htm',
            'chapterTitles': ['第一卷 出发', '序章', '第一章', '第二卷 归来', '终章'],
            'chapterUrls': ['', '2001.htm', '2002.htm', '', '2003.htm'],
            'volumes': [True, False, False, True, False],
        },
    }


class Wenku8RulesTests(unittest.TestCase):
    def setUp(self):
        self.source = json.loads(SOURCE.read_text(encoding='utf-8'))[0]

    def test_import_shape_and_chinese_content_boundary(self):
        self.assertEqual(self.source['bookSourceUrl'], BASE)
        self.assertTrue(self.source['enabled'])
        self.assertEqual(self.source['bookSourceType'], 0)
        self.assertEqual(self.source['loginUrl'], BASE + '/login.php')
        self.assertNotIn('jsLib', self.source)
        self.assertNotIn('nextContentUrl', self.source['ruleContent'])
        self.assertNotIn('nextTocUrl', self.source['ruleToc'])
        self.assertIn('#content@html', self.source['ruleContent']['content'])
        self.assertNotIn('bookUrlPattern', self.source, 'allow native single-detail search fallback')

    def test_gbk_search_template_and_fixtures(self):
        url, options = re.split(r',(?=\{)', self.source['searchUrl'], maxsplit=1)
        self.assertEqual(json.loads(options), {'charset': 'GBK'})
        self.assertIn("searchkey={{java.encodeURI(key, 'GBK')}}", url)
        self.assertIn('page={{page}}', url)
        self.assertIn('searchtype=articlename', url)
        self.assertEqual(quote('测试旅程', encoding='gbk'), '%B2%E2%CA%D4%C2%C3%B3%CC')
        # Fixture wire bytes differ from UTF-8; the JVM test reads these GBK bytes.
        for key in ('listing', 'detail', 'toc', 'chapter'):
            value = wenku8_fixtures()[key]
            self.assertEqual(value.encode('gbk').decode('gbk'), value)
            self.assertNotEqual(value.encode('gbk'), value.encode('utf-8'))

    def test_volume_and_relative_field_rules_remain_local(self):
        toc = self.source['ruleToc']
        self.assertIn('.vcss', toc['chapterList'])
        self.assertIn('.ccss:has(a[href])', toc['chapterList'])
        self.assertEqual(toc['chapterUrl'], '@css:a@href')
        for group in ('ruleSearch', 'ruleBookInfo', 'ruleToc'):
            for name, rule in self.source[group].items():
                with self.subTest(group=group, field=name):
                    self.assertFalse(rule.startswith('./'), 'relative XPath needs an explicit mode')
                    self.assertFalse(rule.startswith('('), 'avoid grouped XPath that returned empty in the fixed engine')


if __name__ == '__main__':
    unittest.main()
