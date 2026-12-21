import test from "node:test";
import assert from "node:assert/strict";
import { conversationIdFromPath, conversationPath } from "./conversationPath.js";

const conversationId = "44bb2983-5b7a-44bb-b1c1-e304c7cea865";

test("maps a conversation UUID to a shareable root path and back", () => {
  assert.equal(conversationPath(conversationId), `/${conversationId}`);
  assert.equal(conversationIdFromPath(`/${conversationId}`), conversationId);
});

test("does not interpret arbitrary or nested paths as conversation IDs", () => {
  assert.equal(conversationIdFromPath("/"), null);
  assert.equal(conversationIdFromPath("/not-a-conversation"), null);
  assert.equal(conversationIdFromPath(`/chat/${conversationId}`), null);
  assert.equal(conversationPath("not-a-uuid"), "/");
});
