import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import test from "node:test";
import ts from "typescript";
import * as cache from "../src/lib/query-cache.ts";

function client(confirm) {
  class ApiError extends Error {
    constructor(status) { super("Request failed"); this.status = status; }
  }
  const mocks = {
    "@/lib/query-cache": cache,
    "react-native": { Platform: { OS: "ios" } },
    "expo-file-system": { File: class {} },
    "@/lib/auth-api": { ApiError, request: confirm },
    "@/lib/session-storage": { readSession: async () => ({ access_token: "test-token" }) },
    "@/i18n": { t: key => key },
  };
  const code = ts.transpileModule(readFileSync(new URL("../src/lib/chat-api.ts", import.meta.url), "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const module = { exports: {} };
  vm.runInNewContext(code, { module, exports: module.exports, require: name => {
    assert.ok(name in mocks, `Unexpected dependency: ${name}`);
    return mocks[name];
  } });
  return module.exports.chatApi;
}

test("approving a return refreshes both posts, account lists and chat previews on the next read", async () => {
  cache.invalidateQueries();
  const keys = ["post:detail:primary", "post:detail:counterpart", "post:list:FOUND", "account:posts", "chat-rooms:test-token:0"];
  let completed = false;
  const reads = new Map();
  const read = key => cache.cachedRead(key, 60000, async () => {
    reads.set(key, (reads.get(key) ?? 0) + 1);
    return completed ? "COMPLETED" : "OPEN";
  });
  for (const key of keys) assert.equal(await read(key), "OPEN");
  const api = client(async () => { completed = true; return { post_status: "COMPLETED" }; });
  await api.confirmPair("room", "counterpart");
  for (const key of keys) {
    assert.equal(await read(key), "COMPLETED");
    assert.equal(reads.get(key), 2);
  }
});

test("a rejected approval surfaces the error and retains the last valid post snapshot", async () => {
  cache.invalidateQueries();
  let reads = 0;
  const read = () => cache.cachedRead("post:detail:primary", 60000, async () => { reads++; return "OPEN"; });
  await read();
  const api = client(async () => { throw new Error("The request was cancelled"); });
  await assert.rejects(api.confirmPair("room"), /cancelled/);
  assert.equal(await read(), "OPEN");
  assert.equal(reads, 1);
});
