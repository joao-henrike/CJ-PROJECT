const test = require("node:test");
const assert = require("node:assert/strict");
const merge = require("deepmerge");

test("blocks __proto__ on a null-prototype target", () => {
  const source = JSON.parse('{"__proto__":{"admin":true}}');
  const result = merge(Object.create(null), source);
  assert.equal(result.admin, undefined);
  assert.equal(Object.getPrototypeOf(result), Object.prototype);
});

test("blocks __proto__ in nested null placeholders", () => {
  const source = JSON.parse('{"session":{"__proto__":{"admin":true}}}');
  const result = merge({ session: null }, source);
  assert.equal(result.session.admin, undefined);
  assert.equal(Object.getPrototypeOf(result.session), Object.prototype);
});

test("blocks an own __proto__ key copied from target", () => {
  const target = JSON.parse('{"__proto__":{"admin":true}}');
  const result = merge(target, {});
  assert.equal(result.admin, undefined);
  assert.equal(Object.hasOwn(result, "__proto__"), false);
  assert.equal(Object.getPrototypeOf(result), Object.prototype);
});

test("blocks __proto__ when cloning array elements", () => {
  const source = JSON.parse('[{"__proto__":{"admin":true}}]');
  const result = merge([], source);
  assert.equal(result[0].admin, undefined);
  assert.equal(Object.getPrototypeOf(result[0]), Object.prototype);
});

test("does not modify the global object prototype", () => {
  const source = JSON.parse('{"__proto__":{"cjSecurityProbe":true}}');
  merge({ session: null }, { session: source });
  assert.equal(Object.prototype.cjSecurityProbe, undefined);
});
