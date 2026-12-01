/* Isolated JS regression of the SAVED jsLib. Native APIs are boundary doubles;
 * this does not claim Rhino/HTTP/Android integration (the native probe is separate).
 * Run via test_translation.py, no npm dependencies and no external requests.
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const crypto = require('node:crypto');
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
    assert.equal(reader.getKey(), identity);
    reads++;
    if (nativeMode === 'throw') throw Error(key);
    return stored === null ? null : JSON.stringify(stored);
  },
  getLoginInfoMap(reader) {
    const raw = reader.getLoginInfo();
    return raw === null ? null : map(JSON.parse(raw));
  }
};
function URI(value) {
  const uri = new URL(value);
  this.getScheme = () => uri.protocol.slice(0, -1);
  this.getHost = () => uri.hostname || null;
  this.getUserInfo = () => uri.username || uri.password || null;
  this.getFragment = () => uri.hash || null;
  this.getQuery = () => uri.search || null;
}
function chain() { return this; }
class InterruptedIOException extends Error {}
function Builder() {
  for (const name of ['followRedirects', 'followSslRedirects', 'retryOnConnectionFailure', 'cookieJar', 'addNetworkInterceptor', 'connectTimeout', 'readTimeout', 'writeTimeout', 'callTimeout']) this[name] = chain;
  this.build = () => ({newCall: request => ({execute: () => {
    calls.push(request);
    const sent = JSON.parse(request.payload);
    const input = sent.messages[1].content;
    assert.equal(sent.model, stored.model);
    assert.equal(sent.stream, false);
    assert.equal([...input].length <= Number(stored.maxChars || 2000), true);
    assert.equal(crypto.createHash('sha256').update(sent.messages[0].content).digest('hex'),
      'b5e3da9aa072eb8afb72134f57301e93a4ccdd404fae9efee08675e5293492ff', 'full user prompt unchanged');
    assert.equal(request.authorization, 'Bearer ' + key);
    if (responseMode === 'throw') throw Error(key);
    if (responseMode === 'timeout') throw {javaException: new InterruptedIOException(key)};
    let value = input.replace(/日本語/g, '中文');
    if (typeof responseMode === 'function') value = responseMode(value, input, calls.length);
    let finish = 'stop';
    if (responseMode === 'empty') value = '';
    if (responseMode === 'unicode') value = '\uD800';
    if (responseMode === 'newline') value += '\nextra';
    if (responseMode === 'fence') value = '```' + value + '```';
    if (responseMode === 'strip-fence') value = value.replace(/```/g, '');
    if (responseMode === 'tokens') value = value.replace(/⟦LGS[0-9]+⟧/, '');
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
  this.post = value => { this.payload = value; return this; };
  this.build = () => this;
}
function parseHtml(html) {
  // Only the test fixture boundary: native JSoup is covered by the separate JVM probe.
  const match = /^<([a-z0-9]+)([^>]*)>([\s\S]*)<\/\1>$/.exec(html);
  let inner = match ? match[3] : html;
  const node = {nodeName: () => match ? match[1] : '#text', getWholeText: () => inner,
    html: value => { if (value !== undefined) inner = value; return inner; },
    outerHtml: () => match ? `<${match[1]}${match[2]}>${inner}</${match[1]}>` : inner};
  return {outputSettings: () => ({prettyPrint: () => {}}), body: () => ({
    text: () => inner.replace(/<[^>]*>/g, ''), childNodes: () => ({size: () => 1, get: () => node})})};
}
const packages = {
  io: {legado: {app: {data: {entities: {BaseSource}}}}},
  java: {net: {URI}, lang: {String: function(bytes) { this.toString = () => Buffer.from(bytes).toString('utf8'); }},
    util: {concurrent: {TimeUnit: {MILLISECONDS: 1}}}, io: {IOException: Error, InterruptedIOException}},
  okhttp3: {OkHttpClient: {Builder}, Interceptor: function(value) { return value; },
    CookieJar: {NO_COOKIES: {}}, MediaType: {parse: v => v},
    RequestBody: {create: (_media, payload) => payload}, Request: {Builder: RequestBuilder}},
  org: {jsoup: {Jsoup: {parseBodyFragment: parseHtml}, parser: {Parser: {unescapeEntities: value => value}}}}
};
const scope = vm.createContext({Packages: packages});
vm.runInContext(source.jsLib, scope);
const library = vm.runInContext('LegadoTranslate', scope);
const local = value => ({getVariable: () => new String(value)});
const on = local('{"translateToChinese":true}');
const html = '<div><p>日本語第一段。</p><p></p><p>日本語第二段<strong title="a>b">強調</strong>😀</p></div>';
const result = html.replace(/日本語/g, '中文');
const passed = [];
function test(name, fn) { fn(); passed.push(name); }
function fails(fn, pattern) {
  let caught;
  try { fn(); } catch (error) { caught = error; }
  assert.ok(caught, 'must not return a partially translated chapter');
  assert.match(String(caught), pattern);
  assert.ok(!String(caught).includes(key), 'no key in visible error');
  return String(caught);
}
test('unset variable defaults on; explicit true also translates', () => {
  for (const setting of ['', '{"translateToChinese":true}']) {
    config();
    assert.equal(library.content(html, local(setting)), result);
    assert.equal(reads, 1); assert.ok(calls.length > 0);
  }
});
test('all other saved JSON values remain opt-out, with zero config reads/API', () => {
  config();
  for (const setting of ['{}', '{"translateToChinese":false}', '{"translateToChinese":"true"}',
    '{"translateToChinese":1}', '{"translateToChinese":null}', 'null', 'false', 'true', '[]']) {
    assert.equal(library.content(html, local(setting)), html);
  }
  assert.equal(reads, 0); assert.equal(calls.length, 0);
});
test('explicit false remains original with absent settings or unusable native interface', () => {
  for (const mode of ['ok', 'throw']) {
    config(); stored = null; nativeMode = mode;
    assert.equal(library.content(html, local('{"translateToChinese":false}')), html);
    assert.equal(adapters, 0); assert.equal(reads, 0); assert.equal(calls.length, 0);
  }
});
test('default-on missing settings gives actionable message and zero requests', () => {
  config(); stored = null;
  fails(() => library.content(html, local('')), /未保存或读不到翻译配置.*保存/);
  assert.equal(reads, 1); assert.equal(calls.length, 0);
});
test('native interface exceptions are distinct and do not expose original error', () => {
  config(); nativeMode = 'throw';
  fails(() => library.content(html, local('')), /无法调用原生翻译配置接口/);
  assert.equal(reads, 1); assert.equal(calls.length, 0);
});
test('paragraphs, empty paragraphs, quoted tag attributes and Unicode retained', () => {
  config(); assert.equal(library.content(html, on), result);
  assert.ok(calls.length); assert.equal(reads, 1);
});
test('long paragraph complete, code point cap and no surrogate splitting', () => {
  config(); const text = '😀あ'.repeat(200) + '。終';
  assert.equal(library.content('<p>' + text + '</p>', on), '<p>' + text + '</p>');
  assert.ok(calls.length > 1);
  for (const request of calls) assert.ok(!/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/.test(JSON.parse(request.payload).messages[1].content));
});
test('default maximum and fully user-configurable model', () => {
  config({maxChars: '', model: 'any-compatible-model'});
  assert.equal(library.content('<p>' + 'あ'.repeat(2101) + '</p>', on), '<p>' + 'あ'.repeat(2101) + '</p>');
  assert.equal(calls.length, 2);
});
test('fresh read sees changed and cleared settings', () => {
  config(); library.content(html, on);
  stored = {...stored, model: 'changed-model'}; library.content(html, on);
  stored = null; fails(() => library.content(html, on), /请先/);
  assert.equal(reads, 3);
});
test('original literal code fences survive translation', () => {
  config();
  const original = '<p>日本語のコード ```x``` を読む。</p>';
  assert.equal(library.content(original, on), '<p>中文のコード ```x``` を読む。</p>');
  assert.equal(calls.length, 1);
});
test('new model code fences are rejected', () => {
  config(); responseMode = 'fence';
  fails(() => library.content('<p>日本語の本文。</p>', on), /代码围栏/);
});
test('removal of original code fences is rejected', () => {
  config(); responseMode = 'strip-fence';
  fails(() => library.content('<p>日本語のコード ```x``` を読む。</p>', on), /代码围栏/);
});
for (const mode of ['empty', 'newline', 'length', 'filtered', 'refusal', 'choices', 'message', 'array', 'invalid', 'oversize', 'status', 'throw', 'unicode']) {
  test('reject ' + mode + ' without partial return/key exposure', () => {
    config(); responseMode = mode; fails(() => library.content(html, on), /中文翻译失败/);
  });
}
test('format token corruption rejects', () => {
  config(); responseMode = 'tokens'; fails(() => library.content(html, on), /格式标记/);
});
test('middle failure is atomic from caller perspective', () => {
  config(); responseMode = 'middle';
  fails(() => library.content('<p>' + 'あ'.repeat(450) + '</p><p>後</p>', on), /完整结束/);
  assert.equal(calls.length, 2);
});
test('bad/empty source and configuration fail before transport', () => {
  for (const change of [{url: 'http://endpoint.invalid/x'}, {url: 'https://endpoint.invalid/x?key=unsafe'},
    {url: 'https://account@host.invalid/x'}, {url: 'https://host.invalid/x#fragment'},
    {maxChars: '127'}, {maxChars: '20001'}, {maxChars: '2.5'}, {apiKey: 'bad\nkey'}, {model: ''}]) {
    config(change); fails(() => library.content(html, on), /中文翻译失败/); assert.equal(calls.length, 0);
  }
  config(); fails(() => library.content('<p> </p>', on), /没有可翻译正文/);
  fails(() => library.content(html, local('not-json')), /不是有效 JSON/);
  assert.equal(calls.length, 0);
});
test('recover fewer/more ordinary blank lines using original layout without another request', () => {
  const original = '<p>日本語甲\n\n \t\n日本語乙\n日本語丙</p>';
  for (const adjust of [value => value.replace(/\n(?:[ \t]*\n)+/g, '\n'),
    value => value.replace(/\n/g, '\n\n　\n')]) {
    config({maxChars: '2000'}); responseMode = adjust;
    assert.equal(library.content(original, on), original.replace(/日本語/g, '中文'));
    assert.equal(calls.length, 1);
  }
});
test('preserve source CRLF, fullwidth margins, blank whitespace and valid inner spaces', () => {
  config();
  const original = '<p>　 日本語甲　\r\n　\t\r\n\t日本語乙 😀　 丙　\r\n</p>';
  responseMode = value => '\n  ' + value.replace(/\r\n/g, '\n').replace(/\n[　\t]*\n/g, '\n') + '\n';
  assert.equal(library.content(original, on), original.replace(/日本語/g, '中文'));
  assert.equal(calls.length, 1);
});
test('same total line count cannot conceal a missing nonempty line', () => {
  config(); responseMode = value => value.replace('中文乙', '');
  const error = fails(() => library.content('<p>日本語甲\n日本語乙\n日本語丙</p>', on), /非空行数不符（原文 3，译文 2）/);
  assert.match(error, /正文片段 1，第 1\/1 块/);
  assert.match(error, /本次未输出完整译文，整章获取失败/);
  assert.match(error, /调小 maxChars.*关闭翻译.*计费.*不会自动重试/);
  assert.equal(calls.length, 1);
});
test('missing, added, merged and split nonempty lines reject', () => {
  for (const change of [value => value.replace(/\n[^\n]+$/, ''), value => value + '\n新增',
    value => value.replace(/\n/g, ''), value => value.replace('甲', '甲\n拆行')]) {
    config(); responseMode = change;
    fails(() => library.content('<p>日本語甲\n日本語乙</p>', on), /非空行数不符/);
    assert.equal(calls.length, 1);
  }
});
test('format tokens may retain their row through blank recovery but cannot move rows or reorder', () => {
  const original = '<p>日本語<em>甲</em>\n\n日本語乙</p>';
  config(); responseMode = value => value.replace('\n\n', '\n');
  assert.equal(library.content(original, on), original.replace(/日本語/g, '中文'));
  config(); responseMode = value => value.replace('⟦LGS1⟧', '').replace('中文乙', '⟦LGS1⟧中文乙');
  fails(() => library.content(original, on), /格式标记跨行.*第 1 个非空行/);
  config(); responseMode = value => value.replace('⟦LGS0⟧', '⟦LGSTEMP⟧').replace('⟦LGS1⟧', '⟦LGS0⟧').replace('⟦LGSTEMP⟧', '⟦LGS1⟧');
  fails(() => library.content(original, on), /格式标记增删或重排（原文 2，译文 2）/);
});
test('format-only lines cannot mask a vanished body line or added body', () => {
  const original = '<p><em>日本語甲</em>\n<em></em>\n日本語乙</p>';
  for (const change of [value => value.replace('中文甲', ''),
    value => value.replace('⟦LGS2⟧⟦LGS3⟧', '⟦LGS2⟧新增⟦LGS3⟧')]) {
    config(); responseMode = change;
    fails(() => library.content(original, on), /正文行与纯格式行不匹配/);
    assert.equal(calls.length, 1);
  }
  config(); responseMode = value => value.replace(/\n/g, '\n\n');
  assert.equal(library.content(original, on), original.replace(/日本語/g, '中文'));
});
test('standalone fence information allows spaces/symbols unchanged and rejects any changed suffix', () => {
  for (const header of ['``` js', '```c#', '``` custom.lang# {mode=1}', '``` 任意 信息']) {
    const original = '<p>日本語前\n' + header + '\nx\n```\n日本語後</p>';
    config(); assert.equal(library.content(original, on), original.replace(/日本語/g, '中文'));
    assert.equal(calls.length, 1);
    config(); responseMode = value => value.replace(header, '```python');
    const error = fails(() => library.content(original, on), /代码围栏所在行或标记改变/);
    assert.match(error, /正文片段 1，第 1\/1 块/);
    for (const privateValue of [key, stored.url, stored.model, '日本語前', '中文前', header]) assert.ok(!error.includes(privateValue));
    assert.equal(calls.length, 1);
  }
});
test('full source line determines whether split chunks belong to a fence header or inline literal', () => {
  const original = '<p>``` ' + 'a'.repeat(124) + ' c#\nx\n```</p>';
  config(); assert.equal(library.content(original, on), original);
  assert.equal(calls.length, 2);
  assert.equal(JSON.parse(calls[1].payload).messages[1].content.split('\n')[0], 'c#');
  config(); responseMode = (value, _input, count) => count === 2 ? value.replace('c#', 'python') : value;
  const error = fails(() => library.content(original, on), /代码围栏所在行或标记改变/);
  assert.match(error, /正文片段 1，第 2\/2 块/);
  assert.equal(calls.length, 2);
  // The opening request sees no closing backticks, but the full source line does.
  const inline = '<p>```' + 'あ'.repeat(122) + '日本語``` 日本語</p>';
  config(); assert.equal(library.content(inline, on), inline.replace(/日本語/g, '中文'));
  assert.ok(calls.length > 1);
  assert.ok(!JSON.parse(calls[0].payload).messages[1].content.slice(3).includes('```'));
});
test('fence rows and language markers cannot change even when total fences match', () => {
  const original = '<p>日本語甲\n```js\nx\n```\n日本語乙</p>';
  for (const change of [value => value.replace('```js\nx', 'js\n```x'),
    value => value.replace('```js', '```python')]) {
    config(); responseMode = change;
    fails(() => library.content(original, on), /代码围栏所在行或标记改变/);
  }
});
test('code blank lines reject additions and removals; ordinary blanks outside code recover', () => {
  const original = '<p>日本語前\n\n```js\nx\n\nz\n```\n\n日本語後</p>';
  for (const change of [value => value.replace('x\n\nz', 'x\nz'),
    value => value.replace('x\n\nz', 'x\n\n\nz')]) {
    config(); responseMode = change;
    fails(() => library.content(original, on), /代码区空行布局改变/);
  }
  config(); responseMode = value => value.replace('前\n\n', '前\n').replace('```\n\n', '```\n');
  assert.equal(library.content(original, on), original.replace(/日本語/g, '中文'));
});
test('literal triple backticks survive; unmatched standalone fence remains conservative', () => {
  for (const original of ['<p>日本語の ``` 字样</p>', '<p>日本語前\n```\n\n日本語後</p>']) {
    config(); assert.equal(library.content(original, on), original.replace(/日本語/g, '中文'));
  }
  config(); responseMode = value => value.replace('```\n\n', '```\n');
  fails(() => library.content('<p>日本語前\n```\n\n日本語後</p>', on), /代码区空行布局改变/);
});
test('recover ordinary blank layouts across chunks without splitting CRLF or Unicode', () => {
  config(); responseMode = value => '\n' + value.replace(/\r\n/g, '\n').replace(/\n\n/g, '\n') + '\n';
  const original = '<p>' + '日本語😀\r\n\r\n'.repeat(70) + '終</p>';
  assert.equal(library.content(original, on), original.replace(/日本語/g, '中文'));
  assert.ok(calls.length > 1);
  config();
  const edge = '<p>' + 'あ'.repeat(127) + '\r\n' + '😀'.repeat(150) + '</p>';
  assert.equal(library.content(edge, on), edge);
  for (const request of calls) assert.ok(!/\r(?!\n)|(?<!\r)\n/.test(JSON.parse(request.payload).messages[1].content));
});
test('fences are atomic at cap and a code region remains protected in a later chunk', () => {
  config();
  const edge = '<p>' + 'あ'.repeat(127) + '```x```' + 'あ'.repeat(140) + '</p>';
  assert.equal(library.content(edge, on), edge);
  assert.equal(calls.reduce((sum, request) => sum + (JSON.parse(request.payload).messages[1].content.match(/```/g) || []).length, 0), 2);
  config(); responseMode = (value, _input, count) => count === 2 ? value.replace('x\n\ny', 'x\ny') : value;
  const code = '<p>```\n' + 'a'.repeat(124) + '\nx\n\ny\n' + 'b'.repeat(180) + '\n```</p>';
  const error = fails(() => library.content(code, on), /代码区空行布局改变/);
  assert.match(error, /第 2\/\d+ 块/);
  assert.equal(calls.length, 2);
  assert.ok(!JSON.parse(calls[1].payload).messages[1].content.includes('```'));
});
test('actionable private errors distinguish completion, refusal, blank, protocol, HTTP and timeout', () => {
  for (const [mode, expected] of [
    ['length', /达到输出长度上限（length）/], ['filtered', /被内容过滤（content_filter）/],
    ['privatefinish', /完成状态缺失或不支持/], ['empty', /接口返回空正文/],
    ['refusal', /接口拒绝翻译/], ['array', /接口消息格式不支持/],
    ['invalid', /不是有效的 Chat Completions JSON/], ['status', /接口 HTTP 401/],
    ['timeout', /请求超时或被中断（总超时 60 秒）/], ['throw', /翻译网络请求失败/],
    ['fence', /代码围栏数量不符（原文 0，译文 2）/]]) {
    config(); responseMode = mode;
    const error = fails(() => library.content('<p>日本語PRIVATE</p>', on), expected);
    assert.match(error, /正文片段 1，第 1\/1 块/);
    assert.match(error, /整章获取失败.*计费.*不会自动重试/);
    for (const privateValue of ['日本語PRIVATE', '中文PRIVATE', stored.url, stored.model]) assert.ok(!error.includes(privateValue));
    assert.equal(calls.length, 1);
  }
});
test('generated login validates without a network request, clears blanks', () => {
  config(); let cleared = 0;
  const loginScope = vm.createContext({Packages: packages, source: {
    getLoginInfoMap: () => map(stored), removeLoginInfo: () => { cleared++; stored = null; }}});
  vm.runInContext(rule.loginUrl.slice(4), loginScope);
  vm.runInContext('login()', loginScope);
  stored = {url: '', apiKey: '', model: '', maxChars: ''};
  vm.runInContext('login()', loginScope); assert.equal(cleared, 1);
  stored = {url: 'https://endpoint.invalid/x', apiKey: key, model: '', maxChars: '128'};
  fails(() => vm.runInContext('login()', loginScope), /请填写/);
  assert.equal(calls.length, 0);
});
console.log(JSON.stringify({pass: true, checks: passed}));
