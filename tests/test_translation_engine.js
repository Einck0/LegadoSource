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
    let value = input.replace(/日本語/g, '中文');
    let finish = 'stop';
    if (responseMode === 'empty') value = '';
    if (responseMode === 'unicode') value = '\uD800';
    if (responseMode === 'newline') value += '\nextra';
    if (responseMode === 'fence') value = '```' + value + '```';
    if (responseMode === 'strip-fence') value = value.replace(/```/g, '');
    if (responseMode === 'tokens') value = value.replace(/⟦LGS[0-9]+⟧/, '');
    if (responseMode === 'length' || (responseMode === 'middle' && calls.length === 2)) finish = 'length';
    if (responseMode === 'filtered') finish = 'content_filter';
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
    util: {concurrent: {TimeUnit: {MILLISECONDS: 1}}}, io: {IOException: Error}},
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
