#!/usr/bin/env node
'use strict';

/**
 * Gera "vetores de referência" (golden vectors) executando o codigo JS ORIGINAL
 * do backend (pre-migracao) sobre um corpus de entradas. Os testes Python
 * comparam suas saidas com estes vetores, provando equivalencia sem precisar
 * do Node em tempo de teste.
 *
 * Uso (requer os fontes antigos, ex.: `git show <commit-pre-migracao>:caminho`):
 *   node generate_golden_vectors.js <accounts-api/app.js> <auth-service/app.js> <pasta-de-saida>
 *
 * Nao depende de nenhum pacote npm: so extrai e executa funcoes puras.
 */

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const [, , accountsPath, authPath, outDir] = process.argv;
if (!accountsPath || !authPath || !outDir) {
  console.error('uso: node generate_golden_vectors.js <accounts app.js> <auth app.js> <outDir>');
  process.exit(2);
}

// Extrai o texto de `function nome(...) { ... }` casando chaves (ignora strings/regex simples).
function extractFunction(source, name) {
  const start = source.indexOf(`function ${name}(`);
  if (start < 0) throw new Error(`funcao ${name} nao encontrada`);
  let depth = 0;
  let seen = false;
  for (let i = source.indexOf('{', start); i < source.length; i++) {
    if (source[i] === '{') { depth++; seen = true; }
    if (source[i] === '}') depth--;
    if (seen && depth === 0) return source.slice(start, i + 1);
  }
  throw new Error(`chaves desbalanceadas em ${name}`);
}

const accountsSrc = fs.readFileSync(accountsPath, 'utf8');
const authSrc = fs.readFileSync(authPath, 'utf8');

const sandbox = vm.createContext({ BILLERS_ACCOUNT_NUMBER: 'BILLERS-0' });
vm.runInContext(
  [
    extractFunction(accountsSrc, 'kindFor'),
    extractFunction(accountsSrc, 'maskName'),
    extractFunction(accountsSrc, 'displayHolder'),
    extractFunction(authSrc, 'isValidCPF'),
  ].join('\n'),
  sandbox
);

// PRNG deterministico (mulberry32) para o corpus aleatorio ser reproduzivel.
function mulberry32(seed) {
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rnd = mulberry32(20260930);
const digits = (n) => Array.from({ length: n }, () => Math.floor(rnd() * 10)).join('');

// ------------------------------------------------------------------ maskName / displayHolder
const names = [
  'Cliente Teste Um', 'Cliente Teste Dois', 'Maria', '  João   da  Silva  ', 'A B C', 'D', '',
  '   ', 'José Álvaro Ñandú', 'Ana-Maria de Souza', 'Ana\tSouza\nLima', 'X Y', 'Conta de sistema',
  'Sistema de Pagamentos (Billers)', 'a', 'ab cd', 'Jean-Luc Picard', "O'Neil McDonald",
];
const mask_name = names.map((n) => [n, sandbox.maskName(n)]);

const holders = [
  ['BILLERS-0', 'Sistema de Pagamentos (Billers)'], ['BILLERS-0', null], ['00001-1', 'Cliente Teste Um'],
  ['00002-2', 'Cliente Teste Dois'], [null, null], ['00009-9', ''], ['00009-9', null], ['billers-0', 'Maria Silva'],
  [undefined, undefined], ['00003-3', '   '],
];
const display_holder = holders.map(([a, n]) => [a ?? null, n ?? null, sandbox.displayHolder(a, n)]);

const kind_for = ['BILLERS-0', '00001-1', 'billers-0', 'BILLERS-00', '', 'BILLERS-0 '].map((a) => [a, sandbox.kindFor(a)]);

// ------------------------------------------------------------------ isValidCPF
const cpfCases = [
  '111.444.777-35', '11144477735', '529.982.247-25', '52998224725', '000.000.000-00', '111.111.111-11',
  '111.444.777-36', '111.444.777-3', '1114447773', '111444777350', ' 111.444.777-35 ', 'abc', '', '   ',
  '111.444.777-35abc', '١١١٤٤٤٧٧٧٣٥', '123.456.789-09', '12345678909', '123.456.789-10', '000.000.001-01',
  '000.000.002-02', '987.654.321-00', '98765432100', '111 444 777 35', '111/444/777/35',
];
for (let i = 0; i < 3000; i++) cpfCases.push(digits(11));
// CPFs validos gerados pelo proprio algoritmo original (completam o corpus com positivos)
for (let i = 0; i < 300; i++) {
  const base = digits(9);
  const dv = (s) => { let sum = 0, w = s.length + 1; for (const d of s) { sum += Number(d) * w; w--; } const r = sum % 11; return r < 2 ? 0 : 11 - r; };
  const d1 = dv(base); const d2 = dv(base + d1);
  cpfCases.push(base + d1 + d2);
}
const is_valid_cpf = cpfCases.map((c) => [c, sandbox.isValidCPF(c)]);
for (const extra of [null, undefined, 0, false]) is_valid_cpf.push([extra === undefined ? '__undefined__' : extra, sandbox.isValidCPF(extra)]);

// ------------------------------------------------------------------ parsing de query/rota
const raws = [
  undefined, '', ' ', '0', '-0', '+0', '1', '5', '10', '25', '100', '101', '999', '-5', '-1', '3', '3.7', '10.0', '1e2', '1E2',
  'abc', '1_0', 'Infinity', '+Infinity', '-Infinity', 'NaN', 'nan', 'inf', '  7  ', '\t8\n', '+5', '.5', '5.', '1e', '.',
  '١٢٣', '9999999999', '1e21', '1e400', '007', '00', '1,5', '1 2', '--5', '5abc', 'true', 'null', 'undefined',
];
const limit = raws.map((r) => [r ?? null, Math.min(Math.max(Number(r) || 25, 1), 100)]);
const offset = raws.map((r) => {
  const v = Math.max(Number(r) || 0, 0);
  return [r ?? null, Number.isFinite(v) ? v : 'Infinity'];
});
const transaction_id = raws.filter((r) => r !== undefined).map((r) => {
  const n = Number(r);
  return [r, Number.isInteger(n) && n > 0 ? n : null];
});

fs.mkdirSync(outDir, { recursive: true });
const write = (file, data) => fs.writeFileSync(path.join(outDir, file), JSON.stringify(data, null, 1) + '\n');
write('accounts_golden.json', { mask_name, display_holder, kind_for, limit, offset, transaction_id });
write('auth_golden.json', { is_valid_cpf });
console.log(`vetores gerados em ${outDir}: ${mask_name.length} nomes, ${is_valid_cpf.length} CPFs, ${raws.length} entradas de query`);
