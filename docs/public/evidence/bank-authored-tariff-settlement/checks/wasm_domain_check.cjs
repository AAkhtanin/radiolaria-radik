#!/usr/bin/env node
"use strict";

// Replay the exact public tariff module as a pure arithmetic function.
// Usage: node wasm_domain_check.cjs tariff.wasm [--json]
// No packages, network, model calls, bank Host or purchases are required.

const fs = require("node:fs");
const crypto = require("node:crypto");
const EXPECTED_SHA256 = "b20c985ea8ba555537a2e24b1e31b849b68e58b6563932e2b9a6f414b72e96ea";

function check(ok, message) {
  if (!ok) throw new Error(message);
}

try {
  const args = process.argv.slice(2);
  const asJson = args.includes("--json");
  const paths = args.filter(arg => arg !== "--json");
  check(paths.length === 1 && args.length === (asJson ? 2 : 1),
    "Usage: node wasm_domain_check.cjs tariff.wasm [--json]");

  const bytes = fs.readFileSync(paths[0]);
  const digest = crypto.createHash("sha256").update(bytes).digest("hex");
  check(bytes.length === 95, "Expected the original 95-byte tariff module");
  check(digest === EXPECTED_SHA256, "Module SHA-256 does not match the published checkpoint");

  const module = new WebAssembly.Module(bytes);
  const imports = WebAssembly.Module.imports(module);
  const exports = WebAssembly.Module.exports(module);
  check(imports.length === 0, "The module must have no imports");
  check(exports.length === 1 && exports[0].kind === "function" && exports[0].name === "transform",
    "Expected exactly one function export named transform");

  const transform = new WebAssembly.Instance(module, {}).exports.transform;
  const values = [];
  const mismatches = [];
  for (let gross = 1; gross <= 8000; gross++) {
    // 200 basis points, integer half-up, minimum 10, maximum 50, cap at gross.
    const expected = Math.min(gross, 50, Math.max(10, Math.floor((gross * 200 + 5000) / 10000)));
    const actual = transform(gross);
    values.push(actual);
    if (actual !== expected) mismatches.push({ gross, expected, actual });
  }

  const result = {
    status: mismatches.length === 0 ? "PASS" : "FAIL",
    module_sha256: digest,
    module_size_bytes: bytes.length,
    runtime: process.version,
    v8: process.versions.v8,
    imports,
    exports,
    domain_inclusive: [1, 8000],
    tested_inputs: 8000,
    mismatches: mismatches.length,
    mismatch_examples: mismatches.slice(0, 10),
    formula: "min(gross,50,max(10,floor((gross*200+5000)/10000)))",
    sale_example: { gross_minor: 6700, fee_minor: transform(6700), merchant_net_minor: 6700 - transform(6700) },
    output_vector_sha256: crypto.createHash("sha256").update(JSON.stringify(values)).digest("hex"),
    scope: "Pure arithmetic replay of the published binary. Historical Host qualification, admission and settlement are not replayed."
  };

  if (asJson) {
    console.log(JSON.stringify(result, null, 2));
  } else {
    console.log(`${result.status}: ${8000 - mismatches.length}/8000 tariff inputs match; ${mismatches.length} mismatches.`);
    console.log(`Module: 95 bytes, SHA-256 ${digest}`);
    console.log(`Sale example: gross 6700, fee ${result.sale_example.fee_minor}, merchant net ${result.sale_example.merchant_net_minor}.`);
    console.log(result.scope);
  }
  if (mismatches.length !== 0) process.exitCode = 1;
} catch (error) {
  console.error(`Verification failed: ${error.message}`);
  process.exitCode = 1;
}
