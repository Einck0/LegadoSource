/* Offline regression of the SAVED jsLib, with native API boundary doubles.
 * JSoup semantics and final BookContent consumption are tested by the JVM probe.
 * No npm dependencies, paid requests, real secrets or external network.
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))[0];
const rule = JSON.parse(fs.readFileSync(0, 'utf8'))[0];
let stored, reads = 0, adapters = 0, calls = [], responseMode = 'ok', nativeMode = 'ok';
const identity = 'https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog.json';
const key = 'SYNTHETIC-NOT-A-REAL-KEY';
function map(value) { return value === null ? null : {get: name => value[name] ?? null}; }
function config(overrides = {}) {
  stored = {url: 'https://endpoint.invalid/v1/chat/completions', apiKey: key, model: 'custom-model', maxChars: '128', ...overrides};
  reads = 0; adapters = 0; calls = []; responseMode = 'ok'; nativeMode = 'ok';
}
function BaseSource(implementation) {
  adapters++;
  assert.deepEqual(Object.keys(implementation).sort(), ['getKey', 'getLoginInfo']);
  Object.assign(this, implementation);
}
BaseSource.DefaultImpls = {
  getLoginInfo(reader) {
    assert.equal(reader.getKey(), identity); reads++;
    if (nativeMode === 'throw') throw Error(key);
    return stored === null ? null : JSON.stringify(stored);
  },
  getLoginInfoMap(reader) { const raw = reader.getLoginInfo(); return raw === null ? null : map(JSON.parse(raw)); }
};
function URI(value) {
  const uri = new URL(value);
  this.getScheme = () => uri.protocol.slice(0, -1); this.getHost = () => uri.hostname || null;
  this.getUserInfo = () => uri.username || uri.password || null;
  this.getFragment = () => uri.hash || null; this.getQuery = () => uri.search || null;
}
function chain() { return this; }
class InterruptedIOException extends Error {}
function Builder() {
  for (const name of ['followRedirects', 'followSslRedirects', 'retryOnConnectionFailure', 'cookieJar', 'addNetworkInterceptor', 'connectTimeout', 'readTimeout', 'writeTimeout', 'callTimeout']) this[name] = chain;
  this.build = () => ({newCall: request => ({execute: () => {
    calls.push(request);
    const sent = JSON.parse(request.payload), input = sent.messages[1].content;
    assert.equal(sent.model, stored.model); assert.equal(sent.stream, false);
    assert.ok([...input].length <= Number(stored.maxChars || 2000), 'budget includes serialized IDs and string escapes');
    assert.match(sent.messages[0].content, /Each object has an integer id and a text string/);
    assert.match(sent.messages[0].content, /Do not summarize, omit details/);
    assert.match(sent.messages[0].content, /Output only a valid JSON array/);
    assert.equal(request.authorization, 'Bearer ' + key);
    if (responseMode === 'throw') throw Error(key);
    if (responseMode === 'timeout') throw {javaException: new InterruptedIOException(key)};
    let value = input.replace(/日本語/g, '中文');
    if (typeof responseMode === 'function') value = responseMode(value, input, calls.length);
    let finish = 'stop';
    if (responseMode === 'empty') value = '';
    if (responseMode === 'unicode') value = '\uD800';
    if (responseMode === 'length' || (responseMode === 'middle' && calls.length === 2)) finish = 'length';
    if (responseMode === 'filtered') finish = 'content_filter';
    if (responseMode === 'privatefinish') finish = key;
    let data = {choices: [{finish_reason: finish, message: {content: value}}]};
    if (responseMode === 'refusal') data.choices[0].message.refusal = 'synthetic';
    if (responseMode === 'choices') data.choices = [];
    if (responseMode === 'message') delete data.choices[0].message;
    if (responseMode === 'array') data.choices[0].message.content = [];
    let bytes = Buffer.from(responseMode === 'invalid' ? key : JSON.stringify(data));
    if (responseMode === 'oversize') bytes = Buffer.alloc(1048577);
    return {code: () => responseMode === 'status' ? 401 : 200,
      peekBody: maximum => ({bytes: () => bytes.subarray(0, maximum)}), close: () => {}};
  }})});
}
function RequestBuilder() {
  this.url = value => { this.endpoint = value; return this; };
  this.header = (name, value) => { if (name === 'Authorization') this.authorization = value; return this; };
  this.post = value => { this.payload = value; return this; }; this.build = () => this;
}
function parseHtml(html) {
  // Small well-formed fixture adapter, NOT an HTML parser or a JSoup claim.
  const decode = t => t.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
  const list = xs => ({size: () => xs.length, get: i => xs[i]});
  function element(name, attrs = '') {
    const children = [];
    return {children, nodeName: () => name, isBlock: () => /^(body|div|p|h[1-6]|ul|ol|li|blockquote)$/.test(name),
      attributes: () => ({html: () => attrs}), childNodes: () => list(children),
      tag: () => ({isEmpty: () => /^(br|img|hr)$/.test(name)}),
      outerHtml: () => `<${name}${attrs}>` + (/^(br|img|hr)$/.test(name) ? '' : children.map(c => c.outerHtml()).join('') + `</${name}>`)};
  }
  const body = element('body'), stack = [body];
  const tokens = html.match(/<!--[\s\S]*?-->|<\/?[a-zA-Z][^>"']*(?:(?:"[^"]*"|'[^']*')[^>"']*)*>|[^<]+/g) || [];
  for (const token of tokens) {
    if (token.startsWith('<!--')) continue;
    if (token.startsWith('</')) { stack.pop(); continue; }
    if (token.startsWith('<')) {
      const m = /^<([a-zA-Z0-9]+)([\s\S]*?)>$/.exec(token), node = element(m[1], m[2]);
      stack.at(-1).children.push(node);
      if (!/^(br|img|hr)$/.test(m[1])) stack.push(node);
    } else stack.at(-1).children.push({nodeName: () => '#text', getWholeText: () => decode(token), outerHtml: () => token});
  }
  return {outputSettings: () => ({prettyPrint: () => {}}), body: () => body};
}
const packages = {
  io: {legado: {app: {data: {entities: {BaseSource}}}}},
  java: {net: {URI}, lang: {String: function(bytes) { this.toString = () => Buffer.from(bytes).toString('utf8'); }},
    util: {concurrent: {TimeUnit: {MILLISECONDS: 1}}}, io: {IOException: Error, InterruptedIOException}},
  okhttp3: {OkHttpClient: {Builder}, Interceptor: function(value) { return value; },
    CookieJar: {NO_COOKIES: {}}, MediaType: {parse: v => v},
    RequestBody: {create: (_media, payload) => payload}, Request: {Builder: RequestBuilder}},
  org: {jsoup: {Jsoup: {parseBodyFragment: parseHtml}}}
};
const scope = vm.createContext({Packages: packages});
vm.runInContext(source.jsLib, scope);
const library = vm.runInContext('LegadoTranslate', scope);
const local = value => ({getVariable: () => new String(value)});
const on = local('{"translateToChinese":true}');
const html = '<div><p>日本語第一段。</p><p></p><p>日本語第二段<strong title="a>b">強調</strong>😀</p></div>';
const result = '<div><p>中文第一段。</p><p></p><p>中文第二段強調😀</p></div>';
const passed = [];
function test(name, fn) { fn(); passed.push(name); }
function fails(fn, pattern) {
  let caught; try { fn(); } catch (error) { caught = error; }
  assert.ok(caught, 'must not return a partially translated chapter'); assert.match(String(caught), pattern);
  for (const privateValue of [key, stored?.url, stored?.model].filter(Boolean)) assert.ok(!String(caught).includes(privateValue));
  return String(caught);
}
function transform(fn) { responseMode = value => JSON.stringify(fn(JSON.parse(value))); }
function texts() { return calls.flatMap(c => JSON.parse(JSON.parse(c.payload).messages[1].content)); }

test('unset defaults on and saved true translates; false opts out before configuration', () => {
  for (const setting of ['', '{"translateToChinese":true}']) {
    config(); assert.equal(library.content(html, local(setting)), result); assert.equal(reads, 1); assert.equal(calls.length, 1);
  }
  for (const setting of ['{}', '{"translateToChinese":false}', '{"translateToChinese":"true"}', '{"translateToChinese":1}', 'null', 'false', 'true', '[]']) {
    config(); stored = null; nativeMode = 'throw'; assert.equal(library.content(html, local(setting)), html);
    assert.equal(adapters, 0); assert.equal(reads, 0); assert.equal(calls.length, 0);
  }
});
test('missing/native unavailable/cleared settings remain distinct and no secret leaks', () => {
  config(); stored = null; fails(() => library.content(html, local('')), /未保存或读不到翻译配置.*保存/); assert.equal(calls.length, 0);
  config(); nativeMode = 'throw'; fails(() => library.content(html, on), /无法调用原生翻译配置接口/); assert.equal(calls.length, 0);
  config(); library.content(html, on); stored.model = 'changed'; library.content(html, on); stored = null;
  fails(() => library.content(html, on), /请先/); assert.equal(reads, 3);
});
test('inline grouped, nested blocks empty paragraphs and local objects stay ordered', () => {
  config({maxChars: '2000'});
  const input = '<div>散文<a href="private">链接</a><p>日本語<em>強調</em><ruby>漢<rp>（</rp><rt>かん</rt><rp>）</rp></ruby><br>次<img src="local.png">後<code>code日本語</code>末</p><p></p></div>';
  const output = library.content(input, on);
  assert.equal(output, '<div>散文链接<p>中文強調漢（かん）<br>次<img src="local.png">後<code>code日本語</code>末</p><p></p></div>');
  assert.deepEqual(texts().map(e => e.text), ['散文链接', '日本語強調漢（かん）', '次', '後', '末']);
  assert.ok(!JSON.stringify(texts()).includes('private')); assert.equal(calls.length, 1);
});
test('format-only and code-only chapter needs no paid request', () => {
  config(); const input = '<p> </p><br><pre>日本語\n\ncode</pre><img src="local">';
  assert.equal(library.content(input, on), input); assert.equal(calls.length, 0);
});
for (const maximum of [128, 2000, 20000]) test('serialized budget and long-slot rejoin at ' + maximum, () => {
  config({maxChars: String(maximum)});
  const text = ('😀あ"\\\n').repeat(maximum), input = '<p>' + text + '</p>';
  assert.equal(library.content(input, on), '<p>' + text.replace(/"/g, '&quot;') + '</p>');
  assert.ok(calls.length > 1);
  const entries = texts(); assert.equal(entries.map(e => e.text).join(''), text);
  assert.deepEqual(entries.map(e => e.id), entries.map((_, i) => i + 1));
  for (const e of entries) assert.ok(!/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/.test(e.text));
});
test('whitespace-only pieces of oversized slots stay local', () => {
  config(); const input = '<p>A' + ' '.repeat(300) + 'B</p>';
  assert.equal(library.content(input, on), input);
  assert.ok(texts().every(e => e.text.trim()));
});
test('default cap is 2000 and model is configurable', () => {
  config({maxChars: '', model: 'any-compatible-model'});
  const input = '<p>' + 'あ'.repeat(2101) + '</p>'; assert.equal(library.content(input, on), input); assert.equal(calls.length, 2);
});
test('reordered IDs and ignored fields restore local order', () => {
  config(); transform(xs => xs.reverse().map(e => ({...e, ignored: '<img src="bad">'})));
  assert.equal(library.content(html, on), result); assert.equal(calls.length, 1);
});
test('one complete outer JSON fence accepted; literal text fences not stripped', () => {
  for (const fence of ['```json', '```', '```JSON']) {
    config(); responseMode = value => '\n' + fence + '\n' + value + '\n```\n';
    assert.equal(library.content('<p>日本語 ```x```</p>', on), '<p>中文 ```x```</p>');
  }
});
test('ordinary line/blank changes, merged and split sentences accepted in one slot', () => {
  for (const output of ['甲乙丙', '甲\n乙\n\n丙', '甲乙。\n丙。']) {
    config(); transform(xs => xs.map(e => ({...e, text: output})));
    assert.equal(library.content('<p>甲\n\n乙\n丙</p>', on), '<p>' + output + '</p>'); assert.equal(calls.length, 1);
  }
});
test('quality blind spot: missing sentence inside same ID is NOT mechanically detectable', () => {
  config(); transform(xs => xs.map(e => ({...e, text: '甲丙'})));
  assert.equal(library.content('<p>甲\n乙\n丙</p>', on), '<p>甲丙</p>'); assert.equal(texts().length, 1);
});
test('quality blind spot: all IDs present cannot detect swapped meanings', () => {
  config(); transform(xs => xs.map((e, i) => ({...e, text: xs[xs.length - i - 1].text})));
  assert.equal(library.content('<p>甲</p><p>乙</p>', on), '<p>乙</p><p>甲</p>');
});
for (const [name, fn, pattern] of [
  ['missing', xs => xs.slice(1), /缺少 ID/], ['duplicate', xs => [xs[0], xs[0]], /ID 重复/],
  ['unknown', xs => [{...xs[0], id: 999}, xs[1]], /ID 未知/], ['id type', xs => [{...xs[0], id: '1'}, xs[1]], /ID 未知或类型错误/],
  ['fraction', xs => [{...xs[0], id: 1.5}, xs[1]], /ID 未知或类型错误/],
  ['text type', xs => [{...xs[0], text: 5}, xs[1]], /非空字符串/], ['empty text', xs => [{...xs[0], text: ' \n'}, xs[1]], /非空字符串/],
  ['surrogate', xs => [{...xs[0], text: '\uD800'}, xs[1]], /Unicode/],
  ['wrong container', _xs => ({}), /JSON 数组/], ['null item', xs => [null, xs[1]], /ID 未知/]
]) test('reject protocol ' + name, () => {
  config(); transform(fn); const error = fails(() => library.content(html, on), pattern);
  assert.match(error, /第 1\/1 批/); assert.equal(calls.length, 1);
  assert.ok(!error.includes('调小 maxChars')); assert.ok(!error.includes('中文第一段'));
});
for (const raw of ['not json', '```json\n[]\n```\nexplanation', 'prefix []', '```json\n```json\n[]\n```\n```']) test('reject malformed output ' + raw.slice(0, 10), () => {
  config(); responseMode = () => raw; fails(() => library.content(html, on), /有效 JSON/); assert.equal(calls.length, 1);
});
for (const tag of ['code', 'pre']) test('F1 local ' + tag + ' brackets cannot activate model text', () => {
  config(); transform(xs => xs.map(e => ({...e, text: 'img src="https://example.invalid/model"'})));
  const input = '<p><' + tag + '>&lt;</' + tag + '>日本語<' + tag + '>&gt;</' + tag + '></p><img src="https://example.invalid/local.png">';
  const output = library.content(input, on);
  assert.ok(output.includes('<' + tag + '>＜</' + tag + '>'));
  assert.ok(output.includes('<' + tag + '>＞</' + tag + '>'));
  assert.equal((output.match(/<img/g) || []).length, 1);
  assert.deepEqual(texts().map(e => e.text), ['日本語']);
});
test('local code text uses the same inert display rule; ordinary text and ruby retained', () => {
  config(); const input = '<p>A<code>x &lt; y &amp; z &gt; 0\n\n</code><ruby>漢<rp>（</rp><rt>かん</rt><rp>）</rp></ruby>B</p>';
  assert.equal(library.content(input, on), '<p>A<code>x ＜ y &amp; z ＞ 0\n\n</code>漢（かん）B</p>');
  assert.ok(texts().every(e => !e.text.includes('x')));
});
test('only image attributes are retained in the local display skeleton', () => {
  config(); const input = '<p title="unsafe &lt;">A<code title="&lt;">x</code>B</p><img src="local.png">';
  assert.equal(library.content(input, on), '<p>A<code>x</code>B</p><img src="local.png">');
});
test('model markup is visibly inert even after final HTML unescape; local image only', () => {
  config(); transform(xs => xs.map(e => ({...e, text: '<img src="bad"><script>bad</script>&lt;img src="entity"&gt;'})));
  const output = library.content('<p>日本語</p><img src="local">', on);
  assert.equal((output.match(/<img/g) || []).length, 1);
  assert.ok(output.includes('＜img src=&quot;bad&quot;＞'));
  assert.ok(output.includes('&amp;lt;img')); // actual final consumption checked natively
});
for (const [mode, expected] of [
  ['length', /达到输出长度上限/], ['filtered', /被内容过滤/], ['privatefinish', /完成状态缺失或不支持/],
  ['empty', /接口返回空正文/], ['refusal', /接口拒绝翻译/], ['array', /接口消息格式不支持/],
  ['choices', /单一 choice/], ['message', /接口消息格式不支持/], ['unicode', /Unicode/],
  ['invalid', /不是有效的 Chat Completions JSON/], ['status', /接口 HTTP 401/], ['oversize', /超过 1 MiB/],
  ['timeout', /请求超时或被中断/], ['throw', /翻译网络请求失败/]
]) test('private actionable transport/envelope error ' + mode, () => {
  config(); responseMode = mode; const error = fails(() => library.content('<p>日本語PRIVATE</p>', on), expected);
  assert.match(error, /第 1\/1 批/); assert.match(error, /整章获取失败.*计费.*不会自动重试/);
  assert.ok(!error.includes('日本語PRIVATE')); assert.equal(calls.length, 1);
});
test('later batch failure never returns or calls caller save, and never retries', () => {
  for (const failure of ['length', 'empty', 'id']) {
    config(); responseMode = (value, _input, n) => n === 2 ? (failure === 'id' ? '[]' : failure === 'empty' ? '' : value) : value;
    if (failure === 'length') responseMode = 'middle';
    let saved = false;
    fails(() => { library.content('<p>' + 'あ'.repeat(450) + '</p>', on); saved = true; }, /第 2\/\d+ 批/);
    assert.equal(saved, false); assert.equal(calls.length, 2);
  }
});
test('invalid configuration fails before transport', () => {
  for (const change of [{url: 'http://endpoint.invalid/x'}, {url: 'https://endpoint.invalid/x?key=unsafe'},
    {url: 'https://account@host.invalid/x'}, {url: 'https://host.invalid/x#fragment'},
    {maxChars: '127'}, {maxChars: '20001'}, {maxChars: '2.5'}, {apiKey: 'bad\nkey'}, {model: ''}]) {
    config(change); fails(() => library.content(html, on), /中文翻译失败/); assert.equal(calls.length, 0);
  }
  config(); fails(() => library.content(html, local('not-json')), /不是有效 JSON/); assert.equal(calls.length, 0);
  fails(() => library.content('<p>\uD800</p>', on), /Unicode/); assert.equal(calls.length, 0);
});
test('generated login validates without network requests and clears blanks', () => {
  config(); let cleared = 0;
  const loginScope = vm.createContext({Packages: packages, source: {
    getLoginInfoMap: () => map(stored), removeLoginInfo: () => { cleared++; stored = null; }}});
  vm.runInContext(rule.loginUrl.slice(4), loginScope); vm.runInContext('login()', loginScope);
  stored = {url: '', apiKey: '', model: '', maxChars: ''}; vm.runInContext('login()', loginScope); assert.equal(cleared, 1);
  stored = {url: 'https://endpoint.invalid/x', apiKey: key, model: '', maxChars: '128'};
  fails(() => vm.runInContext('login()', loginScope), /请填写/); assert.equal(calls.length, 0);
});
console.log(JSON.stringify({pass: true, checks: passed}));
