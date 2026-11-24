import fs from "node:fs";
import path from "node:path";
import { Marked } from "marked";
import hljs from "highlight.js";

export type Level = "CB" | "TB" | "NC";

export type Question = {
  id: string;
  level: Level;
  questionHtml: string;
  answerHtml: string;
};

export type TopicMeta = {
  slug: string;
  title: string;
  description: string;
  group: string;
  count: number;
  levels: Record<Level, number>;
};

export type Topic = TopicMeta & { questions: Question[] };

const CONTENT_DIR = path.join(process.cwd(), "content");

const md = new Marked({
  gfm: true,
  renderer: {
    code({ text, lang }) {
      const language = lang && hljs.getLanguage(lang) ? lang : "plaintext";
      const html = hljs.highlight(text, { language }).value;
      return `<pre><code class="hljs language-${language}">${html}</code></pre>`;
    },
  },
});

function parseFrontMatter(raw: string) {
  const match = raw.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n/);
  const data: Record<string, string> = {};
  if (!match) return { data, body: raw };
  for (const line of match[1].split(/\r?\n/)) {
    const i = line.indexOf(":");
    if (i > 0) data[line.slice(0, i).trim()] = line.slice(i + 1).trim();
  }
  return { data, body: raw.slice(match[0].length) };
}

// Mỗi câu hỏi bắt đầu bằng dòng "### [CB|TB|NC] Nội dung câu hỏi",
// phần còn lại tới câu kế tiếp là đáp án (Markdown).
// id giữ theo vị trí trong file (để tiến độ "đã thuộc" không lệch khi thêm câu mới ở cuối),
// còn thứ tự hiển thị được sắp Cơ bản → Trung bình → Nâng cao.
const LEVEL_ORDER: Record<Level, number> = { CB: 0, TB: 1, NC: 2 };

function parseQuestions(slug: string, body: string): Question[] {
  const blocks = body.split(/^### /m).slice(1);
  const questions = blocks.map((block, i): Question => {
    const nl = block.indexOf("\n");
    const head = (nl === -1 ? block : block.slice(0, nl)).trim();
    const answer = nl === -1 ? "" : block.slice(nl + 1).trim();
    const m = head.match(/^\[(CB|TB|NC)\]\s*(.*)$/);
    return {
      id: `${slug}-${i + 1}`,
      level: (m?.[1] ?? "TB") as Level,
      questionHtml: md.parseInline(m?.[2] ?? head) as string,
      answerHtml: md.parse(answer) as string,
    };
  });
  return questions.sort((a, b) => LEVEL_ORDER[a.level] - LEVEL_ORDER[b.level]);
}

const slugOf = (file: string) => file.replace(/^\d+-/, "").replace(/\.md$/, "");

function files() {
  return fs.readdirSync(CONTENT_DIR).filter((f) => f.endsWith(".md")).sort();
}

function readTopic(file: string): Topic {
  const slug = slugOf(file);
  const { data, body } = parseFrontMatter(fs.readFileSync(path.join(CONTENT_DIR, file), "utf8"));
  const questions = parseQuestions(slug, body);
  const levels: Record<Level, number> = { CB: 0, TB: 0, NC: 0 };
  for (const q of questions) levels[q.level]++;
  return {
    slug,
    title: data.title ?? slug,
    description: data.description ?? "",
    group: data.group ?? "Khác",
    count: questions.length,
    levels,
    questions,
  };
}

export function getTopics(): TopicMeta[] {
  return files().map((f) => {
    const { questions: _q, ...meta } = readTopic(f);
    return meta;
  });
}

export function getTopic(slug: string): Topic | undefined {
  const file = files().find((f) => slugOf(f) === slug);
  return file ? readTopic(file) : undefined;
}
