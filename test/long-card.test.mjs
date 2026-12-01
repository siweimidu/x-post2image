import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { buildArticleCardData, buildLongCardData, buildVideoCardData } from "../scripts/long.mjs";
import { pngSize } from "../scripts/lib/screenshot.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const python = process.env.PYTHON || "python";

test("buildLongCardData keeps title/subtitle and distributes body", () => {
  const tweet = JSON.parse(readFileSync(path.join(root, "test", "fixtures", "long-tweet.json"), "utf8"));
  const data = buildLongCardData(tweet, { text: tweet.text, avatar: "test/fixtures/test-avatar.png", translated: true });
  assert.ok(data.title.length > 0);
  assert.ok(data.left_blocks.length > 0);
  assert.ok(data.right_blocks.some((block) => block.type === "table"));
  assert.equal(data.metrics.likes, 320000);
});

test("buildArticleCardData can emit original + translation segments", () => {
  const tweet = JSON.parse(readFileSync(path.join(root, "test", "fixtures", "long-tweet.json"), "utf8"));
  const data = buildArticleCardData(tweet, {
    text: "这是中文翻译。",
    originalText: "This is the original.",
    bilingual: true,
    avatar: "test/fixtures/test-avatar.png",
    translated: true,
  });
  assert.deepEqual(data.segments.map((segment) => segment.type), ["text", "translation"]);
  assert.equal(data.body_size, 34);
});

test("buildVideoCardData sanitizes bullets/emoji and keeps media", () => {
  const tweet = JSON.parse(readFileSync(path.join(root, "test", "fixtures", "long-tweet.json"), "utf8"));
  tweet.text = "➤ 第一点 🚀\n➤ 第二点";
  const data = buildVideoCardData(tweet, { text: tweet.text, avatar: "test/fixtures/test-avatar.png" });
  assert.ok(data.text.includes("- 第一点"));
  assert.ok(!data.text.includes("➤"));
  assert.ok(!data.text.includes("🚀"));
});

test("Pillow video renderer outputs 1920x1080 frames", async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), "x2i-video-"));
  try {
    const tweet = JSON.parse(readFileSync(path.join(root, "test", "fixtures", "long-tweet.json"), "utf8"));
    const data = buildVideoCardData(tweet, { text: tweet.text, avatar: path.join(root, "test", "fixtures", "test-avatar.png") });
    const input = path.join(dir, "video.json");
    const output = path.join(dir, "frame.png");
    await (await import("node:fs/promises")).writeFile(input, JSON.stringify(data), "utf8");
    const result = spawnSync(python, [
      path.join(root, "scripts", "insight", "render_video_pages.py"),
      "--input",
      input,
      "--output",
      output,
    ], { encoding: "utf8" });
    assert.equal(result.status, 0, result.stderr);
    const meta = JSON.parse(result.stdout);
    assert.equal(meta.layout, "video-16x9");
    assert.ok(meta.files.length >= 2);
    assert.deepEqual(pngSize(meta.files[0]), { width: 1920, height: 1080 });
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("Pillow long-card renderer outputs 1080x720 spread", async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), "x2i-long-render-"));
  try {
    const output = path.join(dir, "long.png");
    const result = spawnSync(python, [
      path.join(root, "scripts", "insight", "render_long_card.py"),
      "--input",
      path.join(root, "test", "fixtures", "long-card-demo.json"),
      "--output",
      output,
    ], { encoding: "utf8" });
    assert.equal(result.status, 0, result.stderr);
    const size = pngSize(output);
    assert.deepEqual(size, { width: 1080, height: 720 });
    const meta = JSON.parse(result.stdout);
    assert.equal(meta.layout, "two-page-spread");
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("Pillow article renderer outputs a tall X card with code block", async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), "x2i-article-render-"));
  try {
    const tweet = JSON.parse(readFileSync(path.join(root, "test", "fixtures", "long-code-tweet.json"), "utf8"));
    const data = buildArticleCardData(tweet, {
      text: tweet.text,
      avatar: path.join(root, "test", "fixtures", "test-avatar.png"),
      translated: true,
    });
    const input = path.join(dir, "article.json");
    const output = path.join(dir, "article.png");
    await (await import("node:fs/promises")).writeFile(input, JSON.stringify(data), "utf8");
    const result = spawnSync(python, [
      path.join(root, "scripts", "insight", "render_article_card.py"),
      "--input",
      input,
      "--output",
      output,
    ], { encoding: "utf8" });
    assert.equal(result.status, 0, result.stderr);
    const meta = JSON.parse(result.stdout);
    assert.equal(meta.layout, "x-article-tall");
    const size = pngSize(output);
    assert.equal(size.width, 1080);
    assert.ok(size.height > 600);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("Pillow two-page renderer outputs two X cards", async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), "x2i-two-page-"));
  try {
    const tweet = JSON.parse(readFileSync(path.join(root, "test", "fixtures", "long-tweet.json"), "utf8"));
    const { buildSpreadCardData } = await import("../scripts/long.mjs");
    const data = buildSpreadCardData(tweet, {
      text: tweet.text,
      avatar: path.join(root, "test", "fixtures", "test-avatar.png"),
      translated: true,
    });
    const input = path.join(dir, "spread.json");
    const output = path.join(dir, "spread.png");
    await (await import("node:fs/promises")).writeFile(input, JSON.stringify(data), "utf8");
    const result = spawnSync(python, [
      path.join(root, "scripts", "insight", "render_two_page.py"),
      "--input",
      input,
      "--output",
      output,
    ], { encoding: "utf8" });
    assert.equal(result.status, 0, result.stderr);
    const meta = JSON.parse(result.stdout);
    assert.equal(meta.layout, "multi-page-x-cards");
    const size = pngSize(output);
    assert.equal(size.width, 1080);
    assert.ok(size.height >= 420);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
